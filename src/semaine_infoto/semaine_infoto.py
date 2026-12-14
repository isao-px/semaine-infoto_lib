# Hello world
"""
Bibliothèque de composants pour l'appareil photo de la semaine infoto.

Ce module regroupe des classes simples pour piloter les composants
électroniques de l'appareil (servo-moteur de l'obturateur, LED,
potentiomètre, photorésistance et bouton) sous MicroPython, ainsi que
des fonctions de calcul photographique (vitesse d'obturation et
ouverture).

Notes
-----
Toutes les tensions sont exprimées en volts, les durées en
millisecondes et les résistances en ohms. Les convertisseurs
analogique-numérique sont lus sur 16 bits (0 à 65535) avec une tension
de référence de 3,3 V.
"""
try:
    from machine import Pin, PWM, ADC, Timer
    from time import sleep_ms
except ImportError:
    pass

class Servo:
    """
    Servo-moteur piloté en PWM, utilisé comme obturateur.

    Le servo est commandé par un signal PWM de 50 Hz (période de 20 ms).
    La durée de l'impulsion, comprise entre `t_min` et `_t_max`, fixe
    l'angle du bras entre 0° et 180°.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche reliée au fil de signal du servo
        (par exemple ``"D2"``).

    Attributes
    ----------
    obj : machine.PWM
        Sortie PWM qui génère le signal de commande.

    Examples
    --------
    >>> servo = Servo("D2")
    >>> servo.write(90)
    >>> servo.shutter("close")
    """

    def __init__(self, pin):
        self.obj = PWM(Pin(pin), freq=50)       # Initialisation du PWM pour le servo
        self._timer = Timer(-1)                 # Timer pour le servo
        self._is_working = False                # Indique si le servo est en train de travailler (True) ou non (False)

        self._T = 20                             # Période en ms
        self._t_min = 0.5                       # Durée d'impulsion minimale en ms
        self._t_max = 2.5                       # Durée d'impulsion maximale en ms

    def write(self, angle):
        """
        Place le bras du servo à l'angle demandé.

        L'angle est d'abord borné entre 0° et 180°, puis converti en durée
        d'impulsion, puis en rapport cyclique sur 16 bits.

        Parameters
        ----------
        angle : float
            Angle cible, en degrés. Une valeur hors de l'intervalle
            [0, 180] est ramenée à la borne la plus proche.

        Returns
        -------
        None
        """
        self._is_working = True
        # Bornage de l'angle
        angle = min(180, angle)
        angle = max(0, angle)

        # Calcul de la durée d'impulsion et des cycles
        t_impulsion = self._t_min + (angle / 180) * (self._t_max - self._t_min)
        cycles = int(t_impulsion / self._T * 65535)
        self.obj.duty_u16(cycles)

        # Relâche le servo si not _is_working
        self._timer.init(mode=Timer.ONE_SHOT, period=500, callback=self._off_callback)

    def shutter(self, action):
        """
        Ouvre ou ferme l'obturateur.

        Parameters
        ----------
        action : {"open", "close"}
            ``"open"`` ouvre l'obturateur, ``"close"`` le ferme. Toute
            autre valeur est ignorée.

        Returns
        -------
        None

        Notes
        -----
        L'ouverture demande un angle de -60°, que `write` ramène à 0°.
        La fermeture place le servo à 60°.
        """
        if action == "open":
            self.write(-60)
        elif action == "close":
            self.write(60)

    def off(self):
        """
        Met le signal PWM à zéro et relâche le servomoteur.

        Returns
        -------
        None
        """
        self.obj.duty_u16(0)

    def _off_callback(self, _=None):
        if not self._is_working:
            self.obj.duty_u16(0)
            self._timer.deinit()

class Led:
    """
    LED de signalisation branchée sur une sortie numérique.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche reliée à la LED (par exemple ``"D12"``).

    Attributes
    ----------
    obj : machine.Pin
        Broche configurée en sortie.

    Examples
    --------
    >>> led = Led("D12")
    >>> led.on(duration=500)                # Allume la LED pendant 500 ms
    >>> led.on(duration=(500, 500, 500))    # LED allumée pendant 500 ms, éteinte pendant 500 ms, allumée pendant 500 ms
    >>> led.off()                           # Éteint la LED
    """

    def __init__(self, pin):
        self.obj = Pin(pin, Pin.OUT)
        self._timer = Timer(-1)
        self._seq = None

    def on(self, duration=None):
        """
        Allume la LED, éventuellement pendant une durée donnée.

        Parameters
        ----------
        duration : int, tuple, optional
            Durée d'allumage, en millisecondes. Si un integer est fourni, la LED
            s'éteint automatiquement une fois ce délai écoulé. Si un tuple est fourni,
            la LED s'allume et s'éteint alternativement pour chaque durée du tuple.
            Par défaut (``None``), la LED reste allumée.

        Returns
        -------
        None

        Notes
        -----
        Peu import que le nombre de cycles soit pair ou impair : la LED s'éteint à la fin de la séquence.
        """
        self._timer.deinit()

        # Si la durée est None : early return
        if duration is None:
            self._timer.deinit()
            self._seq = None
            self.obj.value(1)
            return

        # On harmonise l'integer en tuple si besoin et lance la séquence
        self.obj.value(0)
        self._seq = iter((duration,)) if isinstance(duration, int) else iter(duration)
        self._switch_callback()

    def off(self):
        """
        Éteint la LED.

        Returns
        -------
        None
        """
        self._timer.deinit()
        self._seq = None
        self.obj.value(0)

    def _switch_callback(self, _=None):
        try:
            duration = next(self._seq)
            self.obj.value(not self.obj.value())
            self._timer.init(mode=Timer.ONE_SHOT, period=duration, callback=self._switch_callback)
        except StopIteration:
            self.obj.value(0)
            self._seq = None

class Potentiometre:
    """
    Potentiomètre lu sur une entrée analogique.

    Une première mesure est faite dès la création de l'objet. Appeler
    `update` pour rafraîchir les valeurs.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche analogique reliée au curseur du
        potentiomètre (par exemple ``"A0"``).

    Attributes
    ----------
    obj : machine.ADC
        Convertisseur analogique-numérique associé à la broche.
    analogRead : int
        Dernière valeur brute lue, entre 0 et 65535.
    tensionRead : float
        Dernière tension mesurée, en volts (entre 0 et 3,3 V).

    Examples
    --------
    >>> pot = Potentiometre("A0")
    >>> pot.update()
    >>> pot.tensionRead
    1.65
    """

    def __init__(self, pin):
        self.obj = ADC(Pin(pin))

        self.analogRead = self.obj.read_u16()
        self.tensionRead = (self.obj.read_u16() / 65535) * 3.3

    def update(self):
        """
        Relit le potentiomètre et met à jour les mesures.

        Met à jour `analogRead` et `tensionRead`.

        Returns
        -------
        None

        Notes
        -----
        Deux lectures distinctes de l'ADC sont faites : `tensionRead` ne
        correspond donc pas forcément exactement à `analogRead`.
        """
        self.analogRead = self.obj.read_u16()
        self.tensionRead = (self.obj.read_u16() / 65535) * 3.3

class Photoresistance:
    """
    Photorésistance montée en pont diviseur, utilisée comme luxmètre.

    Le montage attendu est le suivant::

        3,3 V ── photorésistance ── broche ── résistance fixe ── GND

    La tension lue sur la broche permet de calculer la résistance de la
    photorésistance, puis l'éclairement en lux.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche analogique reliée au point milieu du pont
        diviseur (par exemple ``"A6"``).
    valeur_de_la_resistance : float
        Valeur de la résistance fixe du pont diviseur, en ohms.
    n : float, optional
        Nombre d'ouverture associé au capteur. Par défaut 2.5.
    c : float, optional
        Constante d'étalonnage du luxmètre. Par défaut 250.
    iso : float, optional
        Sensibilité du support photosensible. Par défaut 1.

    Attributes
    ----------
    obj : machine.ADC
        Convertisseur analogique-numérique associé à la broche.
    valeur_de_la_resistance : float
        Résistance fixe du pont diviseur, en ohms.
    n : float
        Nombre d'ouverture.
    C : float
        Constante d'étalonnage du luxmètre.
    ISO : float
        Sensibilité du support photosensible.
    analogRead : int or None
        Dernière valeur brute lue (0 à 65535), ``None`` avant le premier
        appel à `update`.
    tensionRead : float or None
        Dernière tension calculée, en volts.
    ohmRead : float or None
        Dernière résistance calculée de la photorésistance, en ohms.
    luxRead : float or None
        Dernier éclairement calculé, en lux.

    Examples
    --------
    >>> capteur = Photoresistance("A6", 10000)
    >>> capteur.update()
    >>> capteur.luxRead
    """

    def __init__(self, pin, valeur_de_la_resistance, n=2.5, c=250, iso=1):
        self.obj = ADC(Pin(pin))
        self.valeur_de_la_resistance = valeur_de_la_resistance
        self.n = n
        self.C = c
        self.ISO = iso

        self.analogRead = None
        self.tensionRead = None
        self.ohmRead = None
        self.luxRead = None

    def update(self):
        """
        Relit le capteur et recalcule tension, résistance et éclairement.

        Met à jour `analogRead`, `tensionRead`, `ohmRead` et `luxRead`.

        Returns
        -------
        None

        Notes
        -----
        La résistance de la photorésistance est déduite du pont diviseur :

        .. math:: R_{photo} = R_{fixe} \\cdot \\frac{3{,}3 - U}{U}

        et l'éclairement est estimé par la loi empirique :

        .. math:: E = 3 \\cdot 10^{7} \\cdot R_{photo}^{-1{,}4}

        La valeur brute est bornée entre 1 et 65534 avant le calcul pour
        éviter une division par zéro aux extrêmes (0 V ou 3,3 V).
        `analogRead` conserve la valeur brute non bornée.
        """
        self.analogRead = self.obj.read_u16()
        # Bornage pour éviter une division par zéro aux extrêmes :
        # 0 -> tension nulle (division ligne suivante), 65535 -> résistance nulle (pow(0, -1.4))
        lecture = min(max(self.analogRead, 1), 65534)
        self.tensionRead = (lecture / 65535) * 3.3
        self.ohmRead = self.valeur_de_la_resistance * (3.3 - self.tensionRead) / self.tensionRead
        self.luxRead = 3 * pow(10, 7) * pow(self.ohmRead, -1.4)

class Bouton:
    """
    Bouton-poussoir branché sur une entrée avec résistance de tirage.

    La broche est configurée avec la résistance de tirage interne
    (``PULL_UP``) : elle lit 1 au repos et 0 quand le bouton est appuyé.
    L'état est inversé pour que `is_pressed` vaille ``True`` quand le
    bouton est enfoncé.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche reliée au bouton (par exemple ``"A3"``).
        L'autre patte du bouton doit être reliée à GND.

    Attributes
    ----------
    obj : machine.Pin
        Broche configurée en entrée avec tirage vers le haut.
    is_pressed : bool
        État du bouton lors du dernier appel à `update`.
    was_pressed : bool
        État du bouton lors de l'appel précédent à `update`. Comparer les
        deux permet de détecter les fronts montants et descendants.
    elapsed_time : int
        Horodatage libre, en millisecondes, à la disposition du programme
        principal (par exemple l'instant du dernier appui). Vaut 0 à la
        création.

    Examples
    --------
    >>> bouton = Bouton("A3")
    >>> bouton.update()
    >>> if bouton.is_pressed and not bouton.was_pressed:
    ...     print("Appui détecté")
    """

    def __init__(self, pin):
        self.obj = Pin(pin, Pin.IN, Pin.PULL_UP)

        self.is_pressed = not self.obj.value()
        self.was_pressed = self.is_pressed
        self.elapsed_time = 0

    def update(self):
        """
        Relit l'état du bouton.

        L'état courant est d'abord recopié dans `was_pressed`, puis
        `is_pressed` reçoit la nouvelle lecture.

        Returns
        -------
        None
        """
        self.was_pressed = self.is_pressed
        self.is_pressed = not self.obj.value()

def calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=1):
    """
    Calcule le temps d'exposition à partir de l'éclairement.

    Parameters
    ----------
    lux : float, optional
        Éclairement de la scène, en lux. Par défaut 1000.
    n : float, optional
        Nombre d'ouverture du diaphragme. Par défaut 2.5.
    c : float, optional
        Constante d'étalonnage du luxmètre. Par défaut 250.
    iso : float, optional
        Sensibilité du support photosensible. Par défaut 1.

    Returns
    -------
    float
        Temps d'exposition, en millisecondes.

    Raises
    ------
    ZeroDivisionError
        Si `lux` ou `iso` vaut 0.

    Notes
    -----
    La formule utilisée est celle de l'exposition incidente :

    .. math:: t = \\frac{N^{2} \\cdot C}{ISO \\cdot E} \\times 1000

    Examples
    --------
    >>> calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=1)
    1562.5
    """
    shutter_speed = (pow(n,2) * c) / (iso * lux) * 1000
    return shutter_speed

def calculate_ouverture(tension_potentiometre = 2.5, f=100, pente=5.45, ordonnee=8.92):
    """
    Calcule le nombre d'ouverture à partir de la tension du potentiomètre.

    Le potentiomètre est couplé au diaphragme : sa tension donne le
    diamètre d'ouverture par une relation affine, et le nombre d'ouverture
    est le rapport entre la focale et ce diamètre.

    Parameters
    ----------
    tension_potentiometre : float, optional
        Tension lue sur le potentiomètre, en volts. Par défaut 2.5.
    f : float, optional
        Distance focale de l'objectif, en millimètres. Par défaut 100.
    pente : float, optional
        Pente de la relation affine tension → diamètre, en mm/V.
        Par défaut 5.45.
    ordonnee : float, optional
        Ordonnée à l'origine de la relation affine, en millimètres.
        Par défaut 8.92.

    Returns
    -------
    float
        Nombre d'ouverture N (sans unité).

    Notes
    -----
    Le diamètre d'ouverture vaut :

    .. math:: D = pente \\cdot U + ordonnee

    et le nombre d'ouverture :

    .. math:: N = \\frac{f}{D}

    À partir de 35 mm d'ouverture (N = f / 35), le potentiomètre sature à 3.3V.
    Passé ce point, l'ouverture est évaluée à 40 mm et N vaut ``f / 40``.

    Examples
    --------
    >>> round(calculate_ouverture(tension_potentiometre=2.5, f=100), 2)
    4.44
    """
    if tension_potentiometre >= 3.3: # Si le diamètre de l'ouverture est supérieur à 35.5 mm
        n = f / 40 # Alors on considère que le diamètre de l'ouverture est de 40 mm
    else: # si la tension du potentiomètre est < 3.3 volts
        n = f / ((pente * tension_potentiometre) + ordonnee)
    return n
