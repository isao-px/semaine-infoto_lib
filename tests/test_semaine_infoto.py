"""Tests exécutés sur PC (CPython) : le matériel MicroPython est simulé."""
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock

machine = MagicMock()
sys.modules["machine"] = machine
time.sleep_ms = MagicMock()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import semaine_infoto as si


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


class TestLed(unittest.TestCase):
    def setUp(self):
        self.led = si.Led(8)
        self.led.obj.reset_mock()
        time.sleep_ms.reset_mock()

    def test_on(self):
        self.led.on()
        self.led.obj.value.assert_called_once_with(1)
        time.sleep_ms.assert_not_called()

    def test_on_duree(self):
        self.led.on(duration=500)
        time.sleep_ms.assert_called_once_with(500)
        self.assertEqual([c.args[0] for c in self.led.obj.value.call_args_list], [1, 0])

    def test_off(self):
        self.led.off()
        self.led.obj.value.assert_called_once_with(0)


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
        capteur = si.Photoresistance("A6", 10000, n=4, c=300, iso=2)
        self.assertEqual(capteur.valeur_de_la_resistance, 10000)
        self.assertEqual((capteur.n, capteur.c, capteur.iso), (4, 300, 2))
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


class TestCalculs(unittest.TestCase):
    def test_temps_de_pose(self):
        self.assertAlmostEqual(si.calculate_shutter_speed(1000, 2.5, 250, 1), 1562.5)
        self.assertAlmostEqual(si.calculate_shutter_speed(), 1562.5)
        self.assertAlmostEqual(si.calculate_shutter_speed(lux=500, n=2, c=250, iso=2), 1000)

    def test_temps_de_pose_lux_nul(self):
        with self.assertRaises(ZeroDivisionError):
            si.calculate_shutter_speed(lux=0)

    def test_ouverture(self):
        self.assertAlmostEqual(si.calculate_ouverture(), 100 / (5.45 * 2.5 + 8.92))
        self.assertAlmostEqual(si.calculate_ouverture(0, f=50), 50 / 8.92)
        self.assertAlmostEqual(si.calculate_ouverture(1, f=50, pente=2, ordonnee=3), 10)

    def test_ouverture_saturation(self):
        for tension in (3.3, 4):
            self.assertAlmostEqual(si.calculate_ouverture(tension, f=100), 2.5)


if __name__ == "__main__":
    unittest.main()
