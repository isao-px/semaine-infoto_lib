# Hello world
"""
Bibliothèque de composants pour l'appareil photo de la semaine infoto.

Ce module regroupe des classes simples pour piloter les composants
électroniques de l'appareil (servomoteur de l'obturateur, LED,
potentiomètre, photorésistance et bouton) sous MicroPython, ainsi que
des fonctions de calcul photographique (vitesse d'obturation et
ouverture).

Notes
-----
Toutes les tensions sont exprimées en volts, les durées en
millisecondes et les résistances en ohms. Les convertisseurs
analogique-numériques sont lus sur 16 bits (0 à 65535) avec une tension
de référence de 3,3 V.
"""
try:
    from machine import Pin, PWM, ADC, Timer
    from time import sleep_ms, ticks_ms
except ImportError:
    pass


class Servo:
    """
    Servo-moteur piloté en PWM, utilisé comme obturateur.

    Le servo est commandé par un signal PWM de 50 Hz (période de 20 ms).
    La durée de l'impulsion, comprise entre 0,5 ms et 2,5 ms, fixe
    l'angle du bras entre 0° et 180°. Le signal est coupé 500 ms après
    chaque mouvement pour mettre le servo en veille.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche reliée au fil de signal du servo
        (par exemple ``"D2"``).

    Attributes
    ----------
    obj : machine.PWM
        Sortie PWM qui génère le signal de commande.

    Methods
    -------
    write(angle)
        Place le bras du servo à l'angle demandé.
    shutter(action)
        Ouvre ou ferme l'obturateur.
    off()
        Coupe le signal PWM et relâche le servo.

    Examples
    --------
    >>> servo = Servo("D2")
    >>> servo.write(90)
    >>> servo.shutter("close")
    """

    def __init__(self, pin):
        # Initialisation du PWM pour le servo
        self.obj = PWM(Pin(pin), freq=50)
        self._timer = Timer(-1)             # Timer pour le servo

        self._periode = 20                  # Période en ms
        self._t_min = 0.5                   # Durée d'impulsion minimale en ms
        self._t_max = 2.5                   # Durée d'impulsion maximale en ms

    def write(self, angle, hold=False):
        """
        Place le bras du servo à l'angle demandé.

        L'angle est d'abord borné entre 0° et 180°, puis converti en durée
        d'impulsion, puis en rapport cyclique sur 16 bits. Un minuteur
        coupe ensuite le signal après 500 ms (mise en veille).

        Parameters
        ----------
        angle : float
            Angle cible, en degrés. Une valeur hors de l'intervalle
            [0, 180] est ramenée à la borne la plus proche.

        hold : bool, optional
            Si ``False`` (par défaut), le signal PWM est coupé après 500 ms.
            Le servo se relâche et le bras est libre.

        Returns
        -------
        None
        """
        # Annule la coupure programmée par un mouvement précédent
        self._timer.deinit()

        # Bornage de l'angle
        angle = min(180, angle)
        angle = max(0, angle)

        # Calcul de la durée d'impulsion et des cycles
        t_impulsion = self._t_min + (angle / 180) * (self._t_max - self._t_min)
        cycles = int(t_impulsion / self._periode * 65535)
        self.obj.duty_u16(cycles)

        # Relâche le servo si not _is_working
        if not hold:
            self._timer.init(mode=Timer.ONE_SHOT, period=500,
                         callback=self._off_callback)

    def shutter(self, action, hold=False):
        """
        Ouvre ou ferme l'obturateur.

        Parameters
        ----------
        action : {"open", "close"}
            ``"open"`` ouvre l'obturateur, ``"close"`` le ferme. Toute
            autre valeur est ignorée.

        hold : bool, optional
            Si ``False`` (par défaut), le signal PWM est coupé après 500 ms.
            Le servo se relâche et le bras est libre.

        Returns
        -------
        None

        Notes
        -----
        L'ouverture demande un angle de -60°, que `write` ramène à 0°.
        La fermeture place le servo à 60°.
        """
        if action == "open":
            self.write(-60, hold=hold)
        elif action == "close":
            self.write(60, hold=hold)

    def off(self):
        """
        Coupe le signal PWM et relâche le servo.

        Le bras n'est plus maintenu en position et peut être déplacé
        à la main.

        Returns
        -------
        None
        """
        self.obj.duty_u16(0)

    def _off_callback(self, _=None):
        """Coupe le signal PWM et réinitialise le timer."""
        self.obj.duty_u16(0)
        self._timer.deinit()


class Led:
    """
    LED de signalisation pilotée en PWM.

    La luminosité est réglée par le rapport cyclique du signal PWM,
    compris entre 0 (éteinte) et 1023 (pleine luminosité). Toutes les
    séquences et tous les effets sont gérés par des minuteurs : aucun
    appel n'est bloquant.

    Parameters
    ----------
    pin : int or str
        Identifiant de la broche reliée à la LED (par exemple ``"D12"``).

    Attributes
    ----------
    obj : machine.PWM
        Sortie PWM qui commande la LED.

    Methods
    -------
    on(duration=None)
        Allume la LED, en continu, pendant une durée ou selon une séquence.
    off()
        Éteint la LED et interrompt toute séquence ou tout effet en cours.
    waving(duration=None)
        Fait varier progressivement la luminosité (effet de respiration).

    Examples
    --------
    >>> led = Led("D12")
    >>> led.on(duration=500)              # Allumée 500 ms
    >>> led.on(duration=(500, 500, 500))  # Allumée, éteinte, allumée
    >>> led.waving(duration=5000)         # Respiration pendant 5 s
    >>> led.off()                         # Éteint la LED
    """

    def __init__(self, pin):
        self.obj = PWM(Pin(pin, Pin.OUT))

        self._switching_timer = Timer(-1)
        self._waving_timer = Timer(-1)
        self._waving_timeout = Timer(-1)
        self._seq = None
        self._waving = {"climbing": True, "state": 0, "active": False}
        self.obj.duty_u16(0)

    def on(self, duration=None):
        """
        Allume la LED, en continu, pendant une durée ou selon une séquence.

        Toute séquence en cours, ainsi qu'un effet `waving`, est d'abord
        interrompue. La séquence est gérée par un minuteur : l'appel n'est
        pas bloquant.

        Parameters
        ----------
        duration : int or tuple of int, optional
            Durée(s) en millisecondes. Un entier allume la LED pendant
            cette durée. Un tuple alterne allumage et extinction, en
            commençant par l'allumage, pour chaque durée du tuple. Par
            défaut (``None``), la LED reste allumée.

        Returns
        -------
        None

        Notes
        -----
        Que le tuple ait un nombre pair ou impair d'éléments, la LED est
        toujours éteinte à la fin de la séquence.
        """
        self._switching_timer.deinit()
        self._waving["active"] = False

        # Si la durée est None : early return
        if duration is None:
            self._seq = None
            self.obj.duty(1023)
            return

        # Unification en tuple
        self.obj.duty(0)
        if isinstance(duration, int):
            duration = (duration,)
        self._seq = iter(duration)
        self._switch_callback()

    def off(self, _=None):
        """
        Éteint la LED et interrompt toute séquence ou tout effet en cours.

        Parameters
        ----------
        _ : machine.Timer, optional
            Ignoré. Permet d'utiliser `off` directement comme callback
            d'un minuteur, qui lui passe le minuteur en argument.

        Returns
        -------
        None
        """
        self._switching_timer.deinit()
        self._waving["active"] = False
        self._seq = None
        self.obj.duty(0)

    def _switch_callback(self, _=None):
        """Inverse l'état de la LED et programme l'étape suivante."""
        try:
            duration = next(self._seq)
            self.obj.duty(1023 if self.obj.duty() == 0 else 0)
            self._switching_timer.init(mode=Timer.ONE_SHOT, period=duration,
                                       callback=self._switch_callback)
        except StopIteration:
            self.obj.duty(0)
            self._seq = None

    def waving(self, duration=None):
        """
        Fait varier progressivement la luminosité (effet de respiration).

        La luminosité monte puis descend d'un pas toutes les 2 ms, soit
        environ 2 s par montée ou par descente (un cycle d'environ 4 s).
        L'effet est géré par un minuteur : l'appel n'est pas bloquant.

        Parameters
        ----------
        duration : int, optional
            Durée de l'effet, en millisecondes. La LED est éteinte à la
            fin. Par défaut (``None``), l'effet continue sans fin.

        Returns
        -------
        None

        Notes
        -----
        Une séquence lancée par `on` est d'abord interrompue. Pour arrêter
        l'effet, appeler `off` (ou `on`).
        """
        self._switching_timer.deinit()
        self._waving_timeout.deinit()
        self._seq = None
        self._waving["active"] = True

        self._waving["state"] = 0
        self._waving_timer.init(mode=Timer.ONE_SHOT, period=2,
                                callback=self._waving_callback)

        if duration is not None:
            self._waving_timeout.init(mode=Timer.ONE_SHOT, period=duration,
                                      callback=self.off)

    def _waving_callback(self, _=None):
        """Avance la rampe de luminosité d'un pas et programme le suivant."""
        if not self._waving["active"]:
            self._waving_timer.deinit()
            self._waving_timeout.deinit()
            return

        if self._waving["state"] <= 0:
            self._waving["climbing"] = True
        elif self._waving["state"] >= 1023:
            self._waving["climbing"] = False

        self._waving["state"] += 1 if self._waving["climbing"] else -1
        self.obj.duty(self._waving["state"])
        self._waving_timer.init(mode=Timer.ONE_SHOT, period=2,
                                callback=self._waving_callback)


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
    analog_read : int
        Dernière valeur brute lue, entre 0 et 65535.
    tension_read : float
        Dernière tension mesurée, en volts (entre 0 et 3,3 V).

    Methods
    -------
    update()
        Relit le potentiomètre et met à jour les mesures.

    Examples
    --------
    >>> pot = Potentiometre("A0")
    >>> pot.update()
    >>> pot.tension_read
    1.65
    """

    def __init__(self, pin):
        self.obj = ADC(Pin(pin))

        self.analog_read = self.obj.read_u16()
        self.tension_read = (self.obj.read_u16() / 65535) * 3.3

    def update(self):
        """
        Relit le potentiomètre et met à jour les mesures.

        Met à jour `analog_read` et `tension_read`.

        Returns
        -------
        None

        Notes
        -----
        Deux lectures distinctes de l'ADC sont faites : `tension_read` ne
        correspond donc pas forcément exactement à `analog_read`.
        """
        self.analog_read = self.obj.read_u16()
        self.tension_read = (self.obj.read_u16() / 65535) * 3.3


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
    c : float, optional
        Constante d'étalonnage du luxmètre. Par défaut 250.
    iso : float, optional
        Sensibilité du support photosensible. Par défaut 4.

    Attributes
    ----------
    obj : machine.ADC
        Convertisseur analogique-numérique associé à la broche.
    valeur_de_la_resistance : float
        Résistance fixe du pont diviseur, en ohms.
    c : float
        Constante d'étalonnage du luxmètre.
    iso : float
        Sensibilité du support photosensible.
    analog_read : int or None
        Dernière valeur brute lue (0 à 65535), ``None`` avant le premier
        appel à `update`.
    tension_read : float or None
        Dernière tension calculée, en volts.
    ohm_read : float or None
        Dernière résistance calculée de la photorésistance, en ohms.
    lux_read : float or None
        Dernier éclairement calculé, en lux.

    Methods
    -------
    update()
        Relit le capteur et recalcule tension, résistance et éclairement.

    Examples
    --------
    >>> capteur = Photoresistance("A6", 10000)
    >>> capteur.update()
    >>> capteur.lux_read
    """

    def __init__(self, pin, valeur_de_la_resistance, c=250, iso=4):
        self.obj = ADC(Pin(pin))
        self.valeur_de_la_resistance = valeur_de_la_resistance
        self.c = c
        self.iso = iso

        self.analog_read = None
        self.tension_read = None
        self.ohm_read = None
        self.lux_read = None

    def update(self):
        """
        Relit le capteur et recalcule tension, résistance et éclairement.

        Met à jour `analog_read`, `tension_read`, `ohm_read` et `lux_read`.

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
        `analog_read` conserve la valeur brute non bornée.
        """
        self.analog_read = self.obj.read_u16()
        # Bornage pour éviter une division par zéro aux extrêmes :
        # 0 -> tension nulle (division ligne suivante),
        # 65535 -> résistance nulle (pow(0, -1.4))
        lecture = min(max(self.analog_read, 1), 65534)
        self.tension_read = (lecture / 65535) * 3.3
        self.ohm_read = (self.valeur_de_la_resistance
                         * (3.3 - self.tension_read)
                         / self.tension_read)
        self.lux_read = 3 * pow(10, 7) * pow(self.ohm_read, -1.4)


class Bouton:
    """
    Bouton-poussoir branché sur une entrée avec résistance de tirage.

    La broche est configurée avec la résistance de tirage interne
    (``PULL_UP``) : elle lit 1 au repos et 0 quand le bouton est appuyé.
    La lecture est inversée par le programme : `is_pressed` vaut ``True``
    quand le bouton est appuyé.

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
        État du bouton lors du dernier appel à `update` : ``True`` si le
        bouton est appuyé.
    was_pressed : bool
        État du bouton lors de l'appel précédent à `update`. Comparer les
        deux permet de détecter les fronts montants et descendants.
    last_press : int
        Valeur de ``ticks_ms()`` au dernier appui détecté, en
        millisecondes. Vaut 0 à la création.
    elapsed_time : int
        Temps écoulé depuis le dernier appui, en millisecondes, recalculé
        à chaque appel à `update`. Vaut 0 à la création.

    Methods
    -------
    update()
        Relit l'état du bouton et mémorise l'état précédent.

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
        self.last_press = 0
        self.elapsed_time = 0

    def update(self):
        """
        Relit l'état du bouton et mémorise l'état précédent.

        L'état courant est d'abord recopié dans `was_pressed`, puis
        `is_pressed` reçoit la nouvelle lecture. Lors d'un nouvel appui
        (passage de relâché à appuyé), `last_press` reçoit l'instant
        courant. `elapsed_time` est ensuite recalculé.

        Returns
        -------
        None
        """
        self.was_pressed = self.is_pressed
        self.is_pressed = not self.obj.value()
        if self.is_pressed and not self.was_pressed:
            self.last_press = ticks_ms()
        self.elapsed_time = ticks_ms() - self.last_press


_last_value = None
_last_values = []
def calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=4, mode=None,
                            alpha=0.1, N=10):
    """
    Calcule le temps d'exposition à partir de l'éclairement.

    Le résultat peut être lissé d'un appel à l'autre par un filtre, choisi
    avec `mode`, pour atténuer le bruit de mesure du luxmètre.

    Parameters
    ----------
    lux : float, optional
        Éclairement de la scène, en lux. Par défaut 1000.
    n : float, optional
        Nombre d'ouverture du diaphragme. Par défaut 2.5.
    c : float, optional
        Constante d'étalonnage du luxmètre. Par défaut 250.
    iso : float, optional
        Sensibilité du support photosensible. Par défaut 4.
    mode : {None, "EMA", "SMA", "SMF", "WMA"}, optional
        Filtre appliqué au temps d'exposition. Par défaut ``None``.

        - ``None`` : aucun filtrage, la valeur instantanée est renvoyée ;
        - ``"EMA"`` : moyenne mobile exponentielle ;
        - ``"SMA"`` : moyenne mobile simple ;
        - ``"SMF"`` : médiane glissante ;
        - ``"WMA"`` : moyenne mobile pondérée linéairement, la valeur la
          plus récente ayant le poids le plus fort.
    alpha : float, optional
        Coefficient de lissage du mode ``"EMA"``, entre 0 et 1. Plus il est
        petit, plus le lissage est fort. Ignoré dans les autres modes.
        Par défaut 0.1.
    N : int, optional
        Taille de la fenêtre glissante des modes ``"SMA"``, ``"SMF"`` et
        ``"WMA"``, en nombre de valeurs (au moins 1). Ignoré dans les
        autres modes. Par défaut 10.

    Returns
    -------
    float
        Temps d'exposition, en millisecondes, filtré selon `mode`.

    Raises
    ------
    ZeroDivisionError
        Si `lux` ou `iso` vaut 0.
    ValueError
        Si `mode` n'est pas l'une des valeurs acceptées.

    Notes
    -----
    La formule utilisée est celle de l'exposition incidente :

    .. math:: t = \\frac{n^{2} \\cdot C}{ISO \\cdot E} \\times 1000

    En mode ``"EMA"``, la valeur renvoyée est :

    .. math:: y_k = \\alpha \\cdot t_k + (1 - \\alpha) \\cdot y_{k-1}

    le premier appel renvoyant directement la valeur instantanée.

    L'historique des filtres est conservé dans des variables globales du
    module : il est commun à tous les appels, et les modes ``"SMA"``,
    ``"SMF"`` et ``"WMA"`` partagent la même fenêtre. Tant que celle-ci
    n'est pas pleine, le calcul porte sur les valeurs disponibles. Les
    appels avec ``mode=None`` ne modifient pas l'historique.

    Examples
    --------
    >>> calculate_shutter_speed(lux=1000, n=2.5, c=250, iso=4)
    390.625
    >>> calculate_shutter_speed(mode="SMA", N=5, lux=1000)
    390.625
    >>> calculate_shutter_speed(mode="SMA", N=5, lux=500)
    585.9375
    """
    global _last_value

    current_value = (pow(n, 2) * c) / (iso * lux) * 1000

    if mode == None:
        return current_value

    if mode == "EMA":
        if _last_value is None:
            _last_value = current_value
        else:
            _last_value = alpha * current_value + (1 - alpha) * _last_value
        return _last_value

    if mode == "SMA":
        _last_values.append(current_value)
        while len(_last_values) > N:
            _last_values.pop(0)
        return sum(_last_values) / len(_last_values)

    if mode == "SMF":
        _last_values.append(current_value)
        while len(_last_values) > N:
            _last_values.pop(0)
        return sorted(_last_values)[len(_last_values) // 2]

    if mode == "WMA":
        _last_values.append(current_value)
        while len(_last_values) > N:
            _last_values.pop(0)
        weights = list(range(1, len(_last_values) + 1))
        weighted_sum = sum(value * weight for value, weight in zip(_last_values, weights))
        return weighted_sum / sum(weights)

    else:
        raise ValueError("Mode de filtrage inconnu. Choisissez parmi None, EMA, SMA, SMF, WMA.")

def calculate_ouverture(tension_potentiometre=2.5, f=100, pente=5.45,
                        ordonnee=8.92):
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

    Lorsque la tension atteint 3,3 V, le potentiomètre est saturé : le
    diamètre est alors fixé à 40 mm et N vaut ``f / 40``.

    Examples
    --------
    >>> round(calculate_ouverture(tension_potentiometre=2.5, f=100), 2)
    4.44
    """
    # Si le diamètre de l'ouverture est supérieur à 35.5 mm
    if tension_potentiometre >= 3.3:
        # Alors on considère que le diamètre de l'ouverture est de 40 mm
        n = f / 40
    else:  # si la tension du potentiomètre est < 3.3 volts
        n = f / ((pente * tension_potentiometre) + ordonnee)
    return n
