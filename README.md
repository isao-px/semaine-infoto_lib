# semaine_infoto

> ### Note de version
> Corrections du fonctionnement du bouton : passage en pull-up avec inversion pour la lecture de l'état. Modification du mode de fonctionnement de la LED : passage en PWM. Ajout d'une fonction waving (imitant un effet de respiration) pour la LED. MàJ de la documentation.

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

## Documentation

> [!TIP]
> La documentation n'est disponible que sur Python sur ordinateur. En microPython, elle est écrasée. 

Une aide est disponible pour chaque fonction et chaque classe. Par exemple, pour la classe `Led` :

```python
import semaine_infoto as si

help(si.Led)
```

Il est aussi possible d'afficher la documentation de la bibliothèque entière :

```python
import semaine_infoto as si

help(si)
```

## Utilisation

Exemple d'utilisation de la bibliothèque pour piloter un obturateur d'appareil photo avec un ESP32, un servo-moteur, une photoresistance, un potentiomètre, un bouton et une LED :

```python
from semaine_infoto import *

led = Led("D6")
servo = Servo("D2")
bouton = Bouton("A3")
photoresistance = Photoresistance("A6", 10000)
potentiometre = Potentiometre("A0")

bouton.update()
photoresistance.update()
potentiometre.update()

temps_ms = calculate_shutter_speed(lux=photoresistance.lux_read, n=2.5, c=250, iso=1)
led.on(duration=(500, 500, 500))

if bouton.is_pressed and not bouton.was_pressed:
    servo.shutter("open")
```
> [!WARNING]
> La présentation des commandes n'est pas exhaustive. Pour plus de détails, consulter la documentation.

## Contenu

| Élément | Rôle                                                                                                                                                                                  |
|---|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `Servo(pin)` | Servo-moteur de l'obturateur (PWM 50 Hz)                                                                                                                                              |
| `Servo.write(angle)` | Place le bras à `angle` degrés, borné entre 0 et 180°                                                                                                                                 |
| `Servo.shutter(action)` | Ouvre (`"open"`, 0°) ou ferme (`"close"`, 60°) l'obturateur                                                                                                                           |
| `Led(pin)` | LED sur une sortie numérique                                                                                                                                                          |
| `Led.on(duration=None)` | Allume la LED indéfiniment par défaut ; avec un integer dans `duration` (ms), l'éteint après ce délai ; avec un tuple, l'allume et l'éteint alternativement selon les temps précisés. |
| `Led.off()` | Éteint la LED                                                                                                                                                                         |
| `Potentiometre(pin)` | Potentiomètre sur une entrée analogique, lu dès la création                                                                                                                           |
| `Potentiometre.update()` | Relit le potentiomètre, puis `analog_read` (0 à 65535), `tension_read` (V)                                                                                                              |
| `Photoresistance(pin, valeur_de_la_resistance, n=2.5, c=250, iso=1)` | Photorésistance en pont diviseur avec une résistance fixe (Ω)                                                                                                                         |
| `Photoresistance.update()` | Relit le capteur, puis `analog_read`, `tension_read` (V), `ohm_read` (Ω), `lux_read` (lx)                                                                                                 |
| `Bouton(pin)` | Bouton-poussoir avec tirage interne vers le haut                                                                                                                                      |
| `Bouton.update()` | Relit le bouton, puis `is_pressed`, `was_pressed` ; `elapsed_time` est libre pour le programme                                                                                        |
| `calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=1)` | Temps de pose en ms                                                                                                                                                                   |
| `calculate_ouverture(tension_potentiometre=2.5, f=100, pente=5.45, ordonnee=8.92)` | Nombre d'ouverture N à partir de la tension du potentiomètre                                                                                                                          |

## Tests

Sur l'ordinateur, avec un faux module `machine` :

```sh
python -m unittest discover -s tests
```

## Licence

MIT, disponible dans le fichier `LICENSE`. Une version est reproduite ici. En cas de différence entre les deux, le fichier `LICENSE` prévaut.

> MIT License
>
> Copyright (c) 2027 Isao Perregaux
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
