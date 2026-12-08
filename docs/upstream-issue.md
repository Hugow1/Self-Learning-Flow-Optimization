**Titel:** Bevindingen bij installatie + voorstel: flow in L/h via Flow Setpoint (werkt op elke pomp)

Hoi! Leuk project — precies de vraag die ik ook had: welke flow is voor mijn huis het zuinigst? Ik heb de PoC naast mijn eigen installatie gelegd (OpenQuatt v0.50.0, HA 2026.11) en liep tegen een paar dingen aan. Ik deel ze hier, met een voorstel.

### Wat ik tegenkwam

1. **De warmte hangt af van een iPWM→flow-ijking van één pomp.** Bij mijn iPWM-stand (50) geeft die curve een flow van 0, en dus ook een warmte en score van 0. Met een andere pomp of leidingweerstand klopt de curve niet.
2. **De teststanden (iPWM 608/555/500) gelden alleen voor die pomp.** Bij een andere pomp geven ze een heel andere flow.
3. **De 90-minutentrigger gaat nooit af.** Hij gebruikt `text_sensor.…`, maar dat is een ESPHome-domein. In Home Assistant heet die entiteit `sensor.…`.
4. **`Manual PWM` wordt aangezet en nooit teruggezet.** Na uitzetten blijft de pomp op de laatste iPWM staan in plaats van terug te gaan naar de eigen flowregeling.
5. **De automatische nulmeting uit de README zit niet in de code.** Ik kon niet vinden waar `K_baseline` wordt vastgelegd.

### Wat ik heb gebouwd

In mijn fork heb ik het pakket herschreven zodat het op elke OpenQuatt werkt, zonder ijking:

- De flow gaat via `number.openquatt_flow_setpoint` in de modus `Flow Setpoint`, dus de PI-regeling van de firmware houdt de flow vast. `Manual PWM` wordt nooit gebruikt.
- Het bereik is instelbaar in L/h (standaard 500–1100, stap 150). De huidige flow doet altijd mee als baseline.
- De score komt uit de energietellers van de firmware: gemeten COP gedeeld door een referentie-COP met tijdgewogen gemiddelde kamer- en buitentemperatuur.
- Jouw opzet blijft: blokken van 90 minuten, klassen laag/hoog rond 3,2 kW, Welford, en de winnaar pas bij 1,5·√(SE_b²+SE_k²) boven de baseline (met n ≥ 6).
- Erbij: een proefstand, één schrijfscript dat alleen een teststand zet als de flowregeling op `Flow Setpoint` staat (de baseline terugzetten lukt altijd), comfortbewaking die de baseline terugzet, blokken die ongeldig worden bij een lowflow-fout of een wegvallende meting, en bij `Uit` gaat de baseline altijd terug.
- Tests voor de Jinja-macro's en een `check_config` tegen HA.

Branch: https://github.com/Hugow1/Self-Learning-Flow-Optimization/tree/flow-setpoint-rewrite

### Let op

Het is een flinke ombouw. De entiteiten van de PoC (`input_boolean.oq_flow_learning_actief`, de `oq_n_*`/`oq_eta_*`-helpers) bestaan niet meer, dus voor bestaande gebruikers is het geen drop-in update.

Lijkt het je wat, dan maak ik graag een PR. Als je liever kleinere fixes op je huidige opzet wilt, kan ik ook alleen punt 3 en 4 aanpassen. Laat maar weten wat je voorkeur heeft.
