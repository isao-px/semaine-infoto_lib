# semaine_infoto

Bibliothèque **MicroPython** pour Arduino à base d'**ESP32** (p. ex. Nano ESP32), destinée à piloter un obturateur d'appareil photo.

Elle utilise le module `machine` du firmware MicroPython : elle ne peut être utilisée avec Python sur un ordinateur que pour lire la documentation.

## Installation sur la carte

`mip`, le gestionnaire de paquets de MicroPython, n'utilise pas PyPI. Il faut donc soit le charger depuis Thonny, soit télécharger le paquet sur l'ordinateur, puis le copier sur la carte :

### Depuis Thonny (recommandé)

Dans Thonny, menu **Outils > Gérer les paquets**, rechercher `semaine_infoto` et cliquer sur **Installer**. La bibliothèque pourrait s'afficher comme `semaine-infoto`. 

Si la recherche ne donne aucun résultat, mais prorpose **Try opening the package directly**, cliquer dessus, puis sur **Installer**.

### Depuis l'ordinateur via mpremote

```sh
pip install mpremote
pip install --no-compile --target lib_carte semaine_infoto
mpremote fs mkdir :lib
mpremote fs cp -r lib_carte/semaine_infoto :lib/
```

Si `:lib` existe déjà, ignorer l'erreur de `mkdir`.

Depuis une copie locale du dépôt, dans le dossier de la bibliothèque, `mpremote mip install package.json` suffit.

## Utilisation

```python
from semaine_infoto import Led, Photoresistance, Servo, calculate_shutter_speed

led = Led(8)
servo = Servo(9)
capteur = Photoresistance("A6", 10000)

capteur.update()
temps_ms = calculate_shutter_speed(lux=capteur.luxRead, n=2.5, c=250, iso=1)
led.on(duration=500)
servo.write(60)
```

## Contenu

| Élément | Rôle |
|---|---|
| `Servo(pin)` | Servo-moteur de l'obturateur (PWM 50 Hz) |
| `Servo.write(angle)` | Place le bras à `angle` degrés, borné entre 0 et 180° |
| `Servo.shutter(action)` | Ouvre (`"open"`, 0°) ou ferme (`"close"`, 60°) l'obturateur |
| `Led(pin)` | LED sur une sortie numérique |
| `Led.on(duration=None)` | Allume la LED ; avec `duration` (ms), l'éteint après ce délai (bloquant) |
| `Led.off()` | Éteint la LED |
| `Potentiometre(pin)` | Potentiomètre sur une entrée analogique, lu dès la création |
| `Potentiometre.update()` | Relit le potentiomètre, puis `analogRead` (0 à 65535), `tensionRead` (V) |
| `Photoresistance(pin, valeur_de_la_resistance, n=2.5, c=250, iso=1)` | Photorésistance en pont diviseur avec une résistance fixe (Ω) |
| `Photoresistance.update()` | Relit le capteur, puis `analogRead`, `tensionRead` (V), `ohmRead` (Ω), `luxRead` (lx) |
| `Bouton(pin)` | Bouton-poussoir avec tirage interne vers le haut |
| `Bouton.update()` | Relit le bouton, puis `is_pressed`, `was_pressed` ; `elapsed_time` est libre pour le programme |
| `calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=1)` | Temps de pose en ms |
| `calculate_ouverture(tension_potentiometre=2.5, f=100, pente=5.45, ordonnee=8.92)` | Nombre d'ouverture N à partir de la tension du potentiomètre |

## Tests

Sur l'ordinateur, avec un faux module `machine` :

```sh
python -m unittest discover -s tests
```

## Licence

MIT, voir le fichier `LICENSE`.
