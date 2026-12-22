# Hello world
from machine import Pin, PWM, ADC
from semaine_infoto import *
from time import ticks_ms, sleep_ms

# Définition des constantes matérielles
VALEUR_DE_LA_RESISTANCE = 10000  # Valeur de la résistance de la photoresistance
CIRCUIT_PHOTORESISTANCE_PIN = "A6"  # Pin du circuit de la photoresistance
BOUTON_PIN = "D3"  # Pin du bouton
LED_PIN = "D6"  # Pin de la LED
SERVO_PIN = "D2"  # Pin du servo-moteur
POTENTIOMETRE_PIN = "A0"  # Pin du potentiomètre

# Constantes et variables de l'appareil
SHUTTER_SPEED_MIN = 200  # Vitesse d'obturation minimale (constante)
ISO = 1  # Sensibilité du papier (constante)
C = 250  # Constante du luxmètre
n = 2.5  # Valeur de l'ouverture (variable)
F = 125  # Valeur de la focale (constante)
diametre_ouverture = 0.0  # Diamètre de l'ouverture (variable)
shutter_is_open = False  # État de l'obturateur (variable)
blob_is_on = False  # État du mode blob (variable)
action_was_just_conducted = False  # Une action a déjà été effectuée durant cet appui de bouton
ongoing_exposure = {"duration": 0, "start": 0}  # Dictionnaire pour suivre l'exposition en cours

# Initialisation
servo = Servo(SERVO_PIN)  # Instance de la classe Servo
servo.shutter("close")  # Homing de l'obturateur
led = Led(LED_PIN)  # Instance de la classe Led
potentiometre = Potentiometre(POTENTIOMETRE_PIN)  # Instance de la classe Potentiometre
bouton = Bouton(BOUTON_PIN)  # Instance de la classe Bouton
# Instance de la classe Photoresistance
photoresistance = Photoresistance(CIRCUIT_PHOTORESISTANCE_PIN, VALEUR_DE_LA_RESISTANCE)

# Définition des signaux faits par la LED pour indiquer le temps de pose.
signaux = {
    "impossible": 2000,
    "court": 500,
    "moyen": (500, 500),
    "long": (500, 500, 500),
    "plus long": (500, 500, 500, 500)
}

##### MAIN #####

while True:
    # MàJ des mesures
    potentiometre.update()
    photoresistance.update()
    bouton.update()

    n = calculate_ouverture(
        tension_potentiometre=potentiometre.tension_read,
        f=F
    )

    shutter_speed = calculate_shutter_speed(
        lux=photoresistance.lux_read,
        n=n,
        c=C,
        iso=ISO
    )

    # En cas de front montant (bouton pressé) :
    if bouton.is_pressed and not bouton.was_pressed:
        print("front montant :", shutter_speed / 1000)

        if not blob_is_on and not shutter_is_open:
            if shutter_speed < SHUTTER_SPEED_MIN:
                led.on(duration=500)
            else:
                servo.shutter("open")
                shutter_is_open = True
                ongoing_exposure = {"duration": shutter_speed, "start": ticks_ms()}

    # Si les conditions pour le mode blob sont remplies :
    if bouton.elapsed_time > 500 and bouton.is_pressed and bouton.was_pressed and not blob_is_on and not action_was_just_conducted:
        print("blob on")
        action_was_just_conducted = True
        if not shutter_is_open:
            servo.shutter("open")
            shutter_is_open = True
        blob_is_on = True

    # Si les conditions pour l'arrêt du mode blob sont remplies :
    if bouton.is_pressed and bouton.was_pressed and blob_is_on and bouton.elapsed_time > 500 and not action_was_just_conducted:
        print("blob off")
        action_was_just_conducted = True
        servo.shutter("close")
        shutter_is_open = False
        blob_is_on = False

    # Si une exposition est en cours, que le temps d'exposition est écoulé et que le blob n'est pas actif :
    if shutter_is_open and ticks_ms() - ongoing_exposure["start"] >= ongoing_exposure["duration"] and not blob_is_on:
        print(
            f"fermeture classique après {(ticks_ms() - ongoing_exposure['start']) / 1000} > {ongoing_exposure['duration'] / 1000}")
        servo.shutter("close")
        shutter_is_open = False

    # En cas de front descendant (bouton relâché) :
    if not bouton.is_pressed and bouton.was_pressed:
        action_was_just_conducted = False

        if blob_is_on and bouton.elapsed_time <= 500:
            if shutter_speed <= SHUTTER_SPEED_MIN:
                led.on(duration=signaux["impossible"])
            elif SHUTTER_SPEED_MIN <= shutter_speed < 1000:
                led.on(duration=signaux["court"])
            elif 1000 <= shutter_speed < 10 * 1000:
                led.on(duration=signaux["moyen"])
            elif 10 * 1000 <= shutter_speed < 60 * 1000:
                led.on(duration=signaux["long"])
            elif 60 * 1000 <= shutter_speed:
                led.on(duration=signaux["plus long"])

    # Temporisation
    sleep_ms(5)
