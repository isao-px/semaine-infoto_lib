"""Tests exécutés sur PC (CPython) : le matériel MicroPython est simulé."""
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock

machine = MagicMock()
sys.modules["machine"] = machine
# Fonctions propres à MicroPython, absentes du module time de CPython
time.sleep_ms = MagicMock()
time.ticks_ms = MagicMock(return_value=0)
# Un objet distinct par minuteur, pour pouvoir les vérifier séparément
machine.Timer.side_effect = lambda *args: MagicMock()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import semaine_infoto as si
from semaine_infoto import semaine_infoto as module


class TestServo(unittest.TestCase):
    def test_borne_angle(self):
        servo = si.Servo(9)
        for angle, cycles in ((-10, 1638), (0, 1638), (180, 8191), (200, 8191)):
            servo.write(angle)
            servo.obj.duty_u16.assert_called_with(cycles)

    def test_angle_intermediaire(self):
        servo = si.Servo(9)
        servo.write(90)  # 1,5 ms sur 20 ms
        servo.obj.duty_u16.assert_called_with(int(1.5 / 20 * 65535))

    def test_shutter(self):
        servo = si.Servo(9)
        servo.shutter("open")  # -60° ramené à 0°
        servo.obj.duty_u16.assert_called_with(1638)
        servo.shutter("close")  # 60°
        servo.obj.duty_u16.assert_called_with(int((0.5 + 60 / 180 * 2) / 20 * 65535))

    def test_shutter_action_inconnue(self):
        servo = si.Servo(9)
        servo.obj.duty_u16.reset_mock()
        servo.shutter("autre")
        servo.obj.duty_u16.assert_not_called()

    def test_relache_apres_500_ms(self):
        servo = si.Servo(9)
        servo.write(90)
        reglages = servo._timer.init.call_args.kwargs
        self.assertEqual(reglages["period"], 500)
        reglages["callback"](servo._timer)  # le minuteur arrive à échéance
        servo.obj.duty_u16.assert_called_with(0)

    def test_hold_annule_la_coupure_precedente(self):
        servo = si.Servo(9)
        servo.shutter("close")
        servo._timer.reset_mock()
        servo.shutter("open", hold=True)
        servo._timer.deinit.assert_called_once_with()
        servo._timer.init.assert_not_called()

    def test_off(self):
        servo = si.Servo(9)
        servo.off()
        servo.obj.duty_u16.assert_called_with(0)


class FauxPWM:
    """PWM simulé : retient le rapport cyclique et l'historique des réglages."""

    def __init__(self):
        self.valeur = 0
        self.historique = []

    def duty(self, valeur=None):
        if valeur is None:
            return self.valeur
        self.valeur = valeur
        self.historique.append(valeur)


class TestLed(unittest.TestCase):
    def setUp(self):
        self.led = si.Led(8)
        self.led.obj = FauxPWM()
        time.sleep_ms.reset_mock()

    def echeance(self, minuteur):
        """Simule l'échéance d'un minuteur et renvoie sa période."""
        reglages = minuteur.init.call_args.kwargs
        reglages["callback"](minuteur)
        return reglages["period"]

    def test_on(self):
        self.led.on()
        self.assertEqual(self.led.obj.valeur, 1023)
        self.led._switching_timer.init.assert_not_called()

    def test_on_duree(self):
        self.led.on(duration=500)
        self.assertEqual(self.led.obj.valeur, 1023)
        self.assertEqual(self.echeance(self.led._switching_timer), 500)
        self.assertEqual(self.led.obj.valeur, 0)
        time.sleep_ms.assert_not_called()  # non bloquant

    def test_on_sequence(self):
        for durees in ((500, 200), (500, 200, 1000)):
            with self.subTest(durees=durees):
                self.led.on(duration=durees)
                for rang, duree in enumerate(durees):
                    self.assertEqual(self.led.obj.valeur, 0 if rang % 2 else 1023)
                    self.assertEqual(self.echeance(self.led._switching_timer), duree)
                self.assertEqual(self.led.obj.valeur, 0)

    def test_off(self):
        self.led.on()
        self.led.off()
        self.assertEqual(self.led.obj.valeur, 0)
        for minuteur in (self.led._switching_timer, self.led._waving_timer,
                         self.led._waving_timeout):
            minuteur.deinit.assert_called_with()

    def test_waving(self):
        self.led.waving()
        for _ in range(2 * 1023):  # une montée, puis une descente
            self.echeance(self.led._waving_timer)
        self.assertEqual(self.led.obj.historique,
                         list(range(1, 1024)) + list(range(1022, -1, -1)))
        self.led._waving_timeout.init.assert_not_called()

    def test_waving_duree(self):
        self.led.waving(duration=5000)
        self.echeance(self.led._waving_timer)
        self.assertEqual(self.echeance(self.led._waving_timeout), 5000)
        self.assertEqual(self.led.obj.valeur, 0)
        self.led._waving_timer.deinit.assert_called_with()


class TestPotentiometre(unittest.TestCase):
    def test_init(self):
        machine.ADC.return_value.read_u16.return_value = 65535
        pot = si.Potentiometre("A0")
        self.assertEqual(pot.analog_read, 65535)
        self.assertAlmostEqual(pot.tension_read, 3.3)

    def test_update(self):
        pot = si.Potentiometre("A0")
        pot.obj.read_u16.return_value = 0
        pot.update()
        self.assertEqual(pot.analog_read, 0)
        self.assertEqual(pot.tension_read, 0)


class TestPhotoresistance(unittest.TestCase):
    def test_init(self):
        capteur = si.Photoresistance("A6", 10000, c=300, iso=2)
        self.assertEqual(capteur.valeur_de_la_resistance, 10000)
        self.assertEqual((capteur.c, capteur.iso), (300, 2))
        self.assertIsNone(capteur.analog_read)
        self.assertIsNone(capteur.tension_read)
        self.assertIsNone(capteur.ohm_read)
        self.assertIsNone(capteur.lux_read)

    def test_update(self):
        capteur = si.Photoresistance("A6", 10000)
        capteur.obj.read_u16.return_value = 32768
        capteur.update()
        self.assertEqual(capteur.analog_read, 32768)
        self.assertAlmostEqual(capteur.tension_read, 1.65, places=3)
        self.assertAlmostEqual(capteur.ohm_read, 10000, delta=1)
        self.assertAlmostEqual(capteur.lux_read, 3e7 * capteur.ohm_read ** -1.4)

    def test_extremes(self):
        capteur = si.Photoresistance("A6", 10000)
        for brut in (0, 65535):
            capteur.obj.read_u16.return_value = brut
            capteur.update()  # ne doit pas lever ZeroDivisionError
            self.assertEqual(capteur.analog_read, brut)
            self.assertGreater(capteur.lux_read, 0)


class TestBouton(unittest.TestCase):
    def test_init(self):
        machine.Pin.return_value.value.return_value = 0  # appuyé
        bouton = si.Bouton("A3")
        self.assertTrue(bouton.is_pressed)
        self.assertTrue(bouton.was_pressed)
        self.assertEqual(bouton.elapsed_time, 0)

    def test_fronts(self):
        bouton = si.Bouton("A3")
        # PULL_UP : 1 = relâché, 0 = appuyé
        bouton.obj.value.return_value = 1
        bouton.update()
        for valeur, attendu in ((1, (False, False)), (0, (True, False)),
                                (0, (True, True)), (1, (False, True))):
            bouton.obj.value.return_value = valeur
            bouton.update()
            self.assertEqual((bouton.is_pressed, bouton.was_pressed), attendu)

    def test_temps_ecoule(self):
        self.addCleanup(setattr, time.ticks_ms, "return_value", 0)
        bouton = si.Bouton("A3")
        # (instant, lecture de la broche, elapsed_time attendu)
        for instant, valeur, attendu in ((900, 1, 900), (1000, 0, 0),
                                         (1600, 0, 600), (1700, 1, 700)):
            time.ticks_ms.return_value = instant
            bouton.obj.value.return_value = valeur
            bouton.update()
            self.assertEqual(bouton.elapsed_time, attendu)
        self.assertEqual(bouton.last_press, 1000)


class TestCalculs(unittest.TestCase):
    def setUp(self):
        # L'historique des filtres est global : le vider avant chaque test
        module._last_value = None
        module._last_values.clear()

    def filtrer(self, temps, **options):
        """Filtre une suite de temps de pose et renvoie le dernier résultat."""
        for t in temps:
            # Avec n = c = iso = 1, le temps de pose vaut 1000 / lux
            resultat = si.calculate_shutter_speed(lux=1000 / t, n=1, c=1, iso=1,
                                                  **options)
        return resultat

    def test_temps_de_pose(self):
        self.assertAlmostEqual(si.calculate_shutter_speed(1000, 2.5, 250, 1), 1562.5)
        self.assertAlmostEqual(si.calculate_shutter_speed(), 390.625)
        self.assertAlmostEqual(si.calculate_shutter_speed(lux=500, n=2, c=250, iso=2), 1000)

    def test_temps_de_pose_lux_nul(self):
        with self.assertRaises(ZeroDivisionError):
            si.calculate_shutter_speed(lux=0)

    def test_filtre_ema(self):
        self.assertAlmostEqual(self.filtrer([100], mode="EMA", alpha=0.25), 100)
        self.assertAlmostEqual(self.filtrer([200], mode="EMA", alpha=0.25), 125)

    def test_filtres_a_fenetre(self):
        # Avec N=3, la première valeur sort de la fenêtre
        for mode, attendu in (("SMA", 300), ("SMF", 200), ("WMA", 2300 / 6)):
            with self.subTest(mode=mode):
                module._last_values.clear()
                self.assertAlmostEqual(
                    self.filtrer([900, 100, 200, 600], mode=mode, N=3), attendu)

    def test_reduction_de_la_fenetre(self):
        self.filtrer([100, 200, 300, 400], mode="SMA", N=4)
        self.assertAlmostEqual(self.filtrer([500], mode="SMA", N=2), 450)

    def test_sans_filtre_historique_intact(self):
        self.filtrer([100, 200])
        self.assertIsNone(module._last_value)
        self.assertEqual(module._last_values, [])

    def test_filtre_inconnu(self):
        with self.assertRaises(ValueError):
            si.calculate_shutter_speed(mode="autre")

    def test_ouverture(self):
        self.assertAlmostEqual(si.calculate_ouverture(), 100 / (5.45 * 2.5 + 8.92))
        self.assertAlmostEqual(si.calculate_ouverture(0, f=50), 50 / 8.92)
        self.assertAlmostEqual(si.calculate_ouverture(1, f=50, pente=2, ordonnee=3), 10)

    def test_ouverture_saturation(self):
        for tension in (3.3, 4):
            self.assertAlmostEqual(si.calculate_ouverture(tension, f=100), 2.5)


if __name__ == "__main__":
    unittest.main()
