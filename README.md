# semaine_infoto

> ### Note de version (0.2.8)
> Création de modes de lissage dans le calcul du temps de pause. Restructuration de la documentation. Correction de bugs mineurs. Mise à jour du fichier de tests sur matériel simulé.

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

> [!NOTE]
> Les extraits ci-dessous montrent comment appeler chaque élément de la bibliothèque, indépendamment les uns des autres. Mis bout à bout, ils ne forment **pas** un programme d'appareil photo : l'assemblage est l'objet de l'exercice.

Les broches et les valeurs sont données à titre d'exemple et sont à adapter au montage.

### Créer les composants

```python
from semaine_infoto import *

servo = Servo("D2")
led = Led("D6")
bouton = Bouton("D3")
potentiometre = Potentiometre("A0")
photoresistance = Photoresistance("A6", 10000)  # Résistance fixe de 10 kΩ
```

### Commander le servo-moteur

```python
servo.write(90)                   # Place le bras à 90°
servo.shutter("close")            # Ferme l'obturateur, puis relâche le servo
servo.shutter("open", hold=True)  # Ouvre l'obturateur et maintient la position
servo.off()                       # Relâche le servo
```

### Commander la LED

```python
led.on()                          # Allumée en continu
led.on(duration=500)              # Allumée 500 ms
led.on(duration=(500, 200, 500))  # Allumée, éteinte, allumée
led.waving(duration=5000)         # Respiration pendant 5 s
led.off()                         # Éteinte
```

> [!NOTE]
> Ces méthodes n'attendent pas la fin du signal ou du mouvement : le programme passe aussitôt à la ligne suivante. Exécutées à la suite, ces lignes s'annulent donc les unes les autres. Il faut les essayer une par une.

### Lire les capteurs

```python
potentiometre.update()
print(potentiometre.tension_read)  # Tension, en volts

photoresistance.update()
print(photoresistance.lux_read)    # Éclairement, en lux

bouton.update()
print(bouton.is_pressed)           # True si le bouton est appuyé
print(bouton.elapsed_time)         # Temps depuis le dernier appui, en ms
```

> [!IMPORTANT]
> Sans appel à `update()`, les valeurs lues restent celles de la mesure précédente.

### Faire les calculs

```python
# Nombre d'ouverture pour une tension de 1,5 V et une focale de 125 mm
calculate_ouverture(tension_potentiometre=1.5, f=125)

# Temps de pose en ms, sans lissage
calculate_shutter_speed(lux=500, n=4, c=250, iso=4)

# Temps de pose en ms, lissé par une moyenne exponentielle
calculate_shutter_speed(lux=500, n=4, c=250, iso=4, mode="EMA", alpha=0.2)

# Temps de pose en ms, lissé par la médiane des 5 dernières valeurs
calculate_shutter_speed(lux=500, n=4, c=250, iso=4, mode="SMF", N=5)
```

Tous les paramètres sont expliqués dans la section [Contenu](#contenu).

## Contenu

| Nom | Type | Sert à |
|---|---|---|
| [`Servo`](#servo) | Classe | Ouvrir et fermer l'obturateur |
| [`Led`](#led) | Classe | Donner des signaux lumineux |
| [`Potentiometre`](#potentiometre) | Classe | Lire la position du diaphragme |
| [`Photoresistance`](#photoresistance) | Classe | Mesurer la lumière |
| [`Bouton`](#bouton) | Classe | Détecter les appuis |
| [`calculate_shutter_speed`](#calculate_shutter_speed) | Fonction | Calculer le temps de pose |
| [`calculate_ouverture`](#calculate_ouverture) | Fonction | Calculer le nombre d'ouverture |

**Unités :** les tensions sont en volts, les durées en millisecondes, les résistances en ohms et les angles en degrés.

**Capteurs :** les attributs de `Potentiometre`, `Photoresistance` et `Bouton` ne changent que lorsque `update()` est appelée. Il faut donc l'appeler à chaque tour de boucle, avant de les lire.

**Attribut `obj` :** chaque classe donne accès, par `obj`, à l'objet MicroPython qu'elle utilise (`PWM`, `ADC` ou `Pin`). Il n'est utile que pour un réglage non prévu par la bibliothèque.

### `Servo`

Servo-moteur qui actionne l'obturateur.

```python
servo = Servo("D2")
```

| Paramètre | Description |
|---|---|
| `pin` | Broche reliée au fil de signal du servo |

#### `Servo.write(angle, hold=False)`

Place le bras à l'angle voulu.

| Paramètre | Description |
|---|---|
| `angle` | Angle entre 0 et 180°. Une valeur hors de cet intervalle est ramenée à la borne la plus proche. |
| `hold` | `False` : le servo est relâché 500 ms après l'ordre ; le bras n'est alors plus retenu, mais le servo cesse de forcer et de consommer. `True` : le servo maintient activement sa position. |

#### `Servo.shutter(action, hold=False)`

Ouvre ou ferme l'obturateur, sans avoir à connaître les angles.

| Paramètre | Description |
|---|---|
| `action` | `"open"` ouvre l'obturateur (bras à 0°), `"close"` le ferme (bras à 60°). Toute autre valeur est ignorée, sans message d'erreur. |
| `hold` | Même rôle que pour `write` |

#### `Servo.off()`

Relâche le servo immédiatement. Sert notamment à terminer un maintien demandé avec `hold=True`.

### `Led`

LED de signalisation à luminosité variable. Chaque nouvel appel à `on`, `off` ou `waving` remplace le signal en cours.

```python
led = Led("D6")
```

| Paramètre | Description |
|---|---|
| `pin` | Broche reliée à la LED |

#### `Led.on(duration=None)`

Allume la LED à pleine luminosité. Le comportement dépend de `duration` :

| Valeur de `duration` | Exemple | Résultat |
|---|---|---|
| Rien (`None`) | `led.on()` | Reste allumée jusqu'au prochain ordre |
| Un entier | `led.on(duration=500)` | Allumée 500 ms, puis éteinte |
| Un tuple d'entiers | `led.on(duration=(500, 200, 1000))` | Allumée 500 ms, éteinte 200 ms, allumée 1000 ms, puis éteinte |

#### `Led.waving(duration=None)`

Fait monter puis descendre doucement la luminosité, comme une respiration. Un cycle complet dure environ 4 s.

| Paramètre | Description |
|---|---|
| `duration` | Durée totale de l'effet, en ms, après laquelle la LED s'éteint. Sans valeur, l'effet continue jusqu'au prochain ordre. |

#### `Led.off()`

Éteint la LED et arrête le signal en cours.

### `Potentiometre`

Potentiomètre couplé au diaphragme : sa tension indique l'ouverture réglée. Une première mesure est faite dès la création.

```python
potentiometre = Potentiometre("A0")
```

| Paramètre | Description |
|---|---|
| `pin` | Broche analogique reliée au curseur du potentiomètre |

#### `Potentiometre.update()`

Fait une nouvelle mesure et met à jour les attributs :

| Attribut | Description |
|---|---|
| `analog_read` | Valeur brute, de 0 à 65535 |
| `tension_read` | Tension, de 0 à 3,3 V. C'est la valeur à donner à `calculate_ouverture`. |

### `Photoresistance`

Photorésistance utilisée comme luxmètre. Elle se branche en série avec une résistance fixe, et la broche mesure la tension entre les deux :

```text
3,3 V ── photorésistance ── broche ── résistance fixe ── GND
```

```python
photoresistance = Photoresistance("A6", 10000)
```

| Paramètre | Par défaut | Description |
|---|---|---|
| `pin` | | Broche analogique reliée entre les deux résistances |
| `valeur_de_la_resistance` | | Valeur de la résistance fixe, en ohms |
| `c` | `250` | Constante d'étalonnage du luxmètre |
| `iso` | `4` | Sensibilité du papier ou du film |

`c` et `iso` sont seulement mémorisés dans les attributs du même nom, comme `valeur_de_la_resistance`. Ils n'influencent pas la mesure et ne sont pas transmis automatiquement à `calculate_shutter_speed`.

#### `Photoresistance.update()`

Fait une nouvelle mesure et met à jour les attributs, qui valent `None` avant le premier appel :

| Attribut | Description |
|---|---|
| `analog_read` | Valeur brute, de 0 à 65535 |
| `tension_read` | Tension mesurée sur la broche, en volts |
| `ohm_read` | Résistance de la photorésistance, en ohms. Elle diminue quand la lumière augmente. |
| `lux_read` | Éclairement estimé, en lux. C'est la valeur à donner à `calculate_shutter_speed`. |

### `Bouton`

Bouton-poussoir, à brancher entre la broche et GND. Aucune résistance externe n'est nécessaire.

```python
bouton = Bouton("D3")
```

| Paramètre | Description |
|---|---|
| `pin` | Broche reliée au bouton |

#### `Bouton.update()`

Relit le bouton et met à jour les attributs :

| Attribut | Description |
|---|---|
| `is_pressed` | `True` si le bouton est appuyé |
| `was_pressed` | Valeur de `is_pressed` à la mise à jour précédente |
| `last_press` | Instant du début du dernier appui, selon l'horloge `ticks_ms()` |
| `elapsed_time` | Temps écoulé depuis le début du dernier appui, en ms. Continue d'augmenter après le relâchement. |

Comparer `is_pressed` et `was_pressed` permet de réagir une seule fois par appui (front montant ou descendant) :

| `is_pressed` | `was_pressed` | Situation |
|---|---|---|
| `True` | `False` | Le bouton vient d'être appuyé |
| `True` | `True` | Le bouton est maintenu |
| `False` | `True` | Le bouton vient d'être relâché |
| `False` | `False` | Le bouton est au repos |

Pour détecter un appui long, combiner l'état et la durée : `bouton.is_pressed and bouton.elapsed_time > 500`.

### `calculate_shutter_speed`

```python
calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=4, mode=None, alpha=0.1, N=10)
```

Renvoie le temps de pose, en **millisecondes** : `n² × c / (iso × lux) × 1000`. Il diminue quand la lumière ou la sensibilité augmente, et augmente quand le diaphragme se ferme (`n` plus grand).

| Paramètre | Par défaut | Description |
|---|---|---|
| `lux` | `1000` | Éclairement de la scène, en lux |
| `n` | `2.5` | Nombre d'ouverture, par exemple celui que renvoie `calculate_ouverture` |
| `c` | `250` | Constante d'étalonnage du luxmètre |
| `iso` | `4` | Sensibilité du papier ou du film |
| `mode` | `None` | Filtre de lissage (voir ci-dessous) |
| `alpha` | `0.1` | Force du lissage en mode `"EMA"`, entre 0 et 1. Plus la valeur est petite, plus le résultat est stable, mais lent à suivre un changement de lumière. |
| `N` | `10` | Nombre de valeurs prises en compte par les modes `"SMA"`, `"SMF"` et `"WMA"` (au moins 1) |

La fonction lève une `ZeroDivisionError` si `lux` ou `iso` vaut 0, et une `ValueError` si `mode` est inconnu.

#### Modes de lissage

La mesure de lumière varie légèrement d'une lecture à l'autre. Un filtre combine les derniers résultats pour stabiliser le temps de pose :

| `mode` | Méthode | Intérêt |
|---|---|---|
| `None` | Aucun filtre | Réaction immédiate, mais résultat instable |
| `"EMA"` | Moyenne exponentielle : le nouveau résultat compte pour `alpha`, l'ancien pour le reste | Lissage réglable, sans liste de valeurs à mémoriser |
| `"SMA"` | Moyenne des `N` dernières valeurs | Le plus simple à comprendre |
| `"SMF"` | Médiane des `N` dernières valeurs | Ignore les valeurs aberrantes isolées |
| `"WMA"` | Moyenne des `N` dernières valeurs, où les plus récentes comptent davantage | Suit les changements plus vite que `"SMA"` |

> [!IMPORTANT]
> Un filtre n'agit que si la fonction est appelée régulièrement, par exemple à chaque tour de boucle. L'historique est commun à tout le programme : il vaut mieux garder un seul mode et ne filtrer qu'une seule mesure.

### `calculate_ouverture`

```python
calculate_ouverture(tension_potentiometre=2.5, f=100, pente=5.45, ordonnee=8.92)
```

Renvoie le nombre d'ouverture (le « N » de f/N, sans unité). La tension du potentiomètre donne d'abord le diamètre du diaphragme, `pente × tension + ordonnee`, puis la focale est divisée par ce diamètre.

| Paramètre | Par défaut | Description |
|---|---|---|
| `tension_potentiometre` | `2.5` | Tension du potentiomètre, en volts (`potentiometre.tension_read`) |
| `f` | `100` | Distance focale de l'objectif, en millimètres |
| `pente` | `5.45` | Augmentation du diamètre par volt, en mm/V |
| `ordonnee` | `8.92` | Diamètre correspondant à 0 V, en millimètres |

`pente` et `ordonnee` dépendent du montage : il faut les mesurer à nouveau si le potentiomètre ou l'objectif change. À partir de 3,3 V, le potentiomètre est en butée et le diamètre est fixé à 40 mm.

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
