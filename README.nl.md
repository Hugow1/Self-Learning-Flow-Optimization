[🇬🇧 English](README.md) | 🇳🇱 Nederlands

# Zelflerende Flow-optimalisatie voor OpenQuatt
https://github.com/OpenQuatt/OpenQuatt

## Inleiding
Een warmtepomp geeft zijn warmte af aan het water dat door je radiatoren of vloerverwarming stroomt. Hoe snel dat water stroomt (de **flow**, in liter per uur), bepaalt direct hoe warm het water wordt en hoeveel stroom de installatie verbruikt:
- **Stroomt het water langzamer?** Dan neemt elke liter water meer warmte op ($\Delta T$ wordt groter). Daardoor stijgt de aanvoertemperatuur ($T_{aanvoer}$) en loopt de druk in de warmtepomp op — zelfs op de laagste stand (30 Hz).
- **Stroomt het water sneller?** Dan blijft de aanvoertemperatuur ($T_{aanvoer}$) lager, maar verbruikt de waterpomp zelf meer stroom. Ook komt het water warmer terug bij de warmtepomp, waardoor die zijn warmte minder goed kwijt kan.

Elk huis is anders. Het ene huis heeft alleen radiatoren, het andere vloerverwarming, en weer een ander huis heeft allebei. Daarom werkt één vaste instelling niet voor iedereen het beste.

Dit project laat Home Assistant **zelf meten en leren** welke watersnelheid in jouw huis het meeste rendement oplevert. Het systeem test verschillende standen steeds over een volledige werkcyclus en kiest pas een nieuwe stand als de metingen met voldoende zekerheid laten zien dat die zuiniger is.

---

## 1. Probleemstelling & Motivatie (Radiatoren, VVW en Mix)
Bij watergedragen warmtepompsystemen is het kiezen van de optimale waterflow een afweging tussen warmteoverdracht en pompenergie. Omdat de warmteafgifte wordt bepaald door de gemiddelde watertemperatuur ($T_{gem} = \frac{T_{aanvoer} + T_{retour}}{2}$), dwingt een hogere $\Delta T$ ($T_{aanvoer} - T_{retour}$) altijd een hogere aanvoertemperatuur ($T_{aanvoer}$) af.

Het optimale $\Delta T$-venster en hydraulische gedrag verschuiven per afgiftesysteem:

| Systeemtype | Typische optimale $\Delta T$ | Thermisch & hydraulisch gedrag |
| :--- | :--- | :--- |
| **Alleen radiatoren** | **5,0 – 6,5 K** | Radiatoren hebben relatief weinig waterinhoud. Bij te lage flow (hoge $\Delta T$) neemt de turbulentie in de platenwisselaar en radiatoren af; bij te hoge flow stijgt het pompverbruik en kan het koudemiddel in de wisselaar minder goed afkoelen. |
| **Alleen vloerverwarming (VVW)** | **3,0 – 5,0 K** | VVW heeft een groot afgifteoppervlak en grote thermische massa, waardoor $T_{aanvoer}$ al laag ligt (28–35 °C). Een hogere flow houdt de vloer gelijkmatiger warm en verlaagt de condensordruk, zolang het kubische pompverbruik beperkt blijft. |
| **Mix (radiatoren + VVW)** | **4,5 – 6,0 K** *(primair circuit)* | De radiatoren bepalen hier de benodigde aanvoertemperatuur. Een mengverdeler met eigen pomp trekt de primaire en secundaire flow uit elkaar, waardoor $T_{retour}$ snel oploopt als het primaire debiet te hoog wordt. |

Omdat leidingweerstand, pompcurve en afgifte-oppervlak per woning verschillen, is één vast $\Delta T$-getal in firmware nooit voor elke woning ideaal.

---

## 2. Wat deze versie doet

> Dit is een herschrijving van de oorspronkelijke proof-of-concept. Zie [Verschil met de PoC](#8-verschil-met-de-poc) voor wat er anders is en waarom.

Het pakket test om de beurt een paar **flowstanden in L/h**. Elke stand houdt het een vast **blok** van 90 minuten (instelbaar) vast. Aan het eind van het blok meet het hoe zuinig de warmtepomp die tijd draaide. Na genoeg blokken per stand weet je welke flow in jouw huis het beste werkt.

- De flow gaat via `number.openquatt_flow_setpoint` in de firmwaremodus **`Flow Setpoint`**. De PI-regeling van OpenQuatt houdt de pomp zelf op die flow. Er is dus geen ijking per pomp nodig, en `Manual PWM` wordt nooit gebruikt.
- Het bereik stel je zelf in: minimum, maximum en stapgrootte in L/h (standaard 500–1100, stap 150). Je huidige flow (de **baseline**) doet altijd mee als stand.
- Het pakket houdt de resultaten apart bij voor **laag** en **hoog** vermogen (grens standaard 3,2 kW gemiddeld over het blok), want de beste flow kan per vermogen verschillen.

## 3. De score

Per blok:

$$\text{COP}_{blok} = \frac{\Delta E_{warmte}}{\Delta E_{stroom}}$$

uit de cumulatieve energietellers van de firmware, en

$$\text{COP}_{ref} = \frac{T_{kamer} + \text{offset} + 273{,}15}{T_{kamer} + \text{offset} - T_{buiten}}$$

met de tijdgewogen gemiddelde kamer- en buitentemperatuur over het blok (offset standaard 25 K).

$$\text{score} = \frac{\text{COP}_{blok}}{\text{COP}_{ref}} \times 100$$

De referentie haalt het grootste deel van het weereffect eruit: bij kouder weer daalt de COP vanzelf, en de referentie daalt mee. Een hogere score is zuiniger. De score is geen percentage van een "ideale" warmtepomp; vergelijk alleen scores van dezelfde installatie met elkaar.

**Wanneer telt een blok mee?** Alleen als alles klopt:

| Reden ongeldig | Wanneer |
|---|---|
| `herstart` | HA is tijdens het blok herstart |
| `proefstand` | het blok liep (deels) in de proefstand (de flow is toen niet echt veranderd) |
| `bron_weg` | een meting (kamer- of buitentemperatuur, een energieteller of de flow) werd onbeschikbaar |
| `koelen` | de warmtepomp ging koelen (CM5) |
| `lowflow` | de firmware meldde een te lage flow |
| `setpoint_gewijzigd` | het kamersetpoint veranderde tijdens het blok |
| `comfort` | het werd te koud (zie Veiligheid) |
| `te_weinig_energie` | minder dan 0,1 kWh stroom of geen bruikbare meting |
| `te_kort_gedraaid` | de warmtepomp verwarmde minder dan 70% van het blok |
| `flow_afwijking` | de gemeten flow week gemiddeld meer dan 15% af van de stand |
| `modus_gewijzigd` | de modus is tijdens het blok veranderd |

Ontdooiingen tellen gewoon mee: die horen bij het echte rendement.

In `Winnaar toepassen` wordt nooit van blokken geleerd. Faalt een stand drie keer op `flow_afwijking`, `lowflow` of `comfort` (en vaker dan dat hij lukte), dan geldt hij als **onhaalbaar**: hij wordt niet meer gekozen en houdt "klasse klaar" niet tegen. De baseline zelf wordt nooit onhaalbaar.

**Winnaar.** Per klasse houdt het pakket per stand het aantal blokken, het gemiddelde en de spreiding bij (Welford). Een stand wint pas als die stand én de baseline allebei minstens 6 geldige blokken hebben, en het gemiddelde hoger ligt dan de baseline plus $1{,}5 \cdot \sqrt{SE_b^2 + SE_k^2}$. Anders blijft de baseline de winnaar. Is een klasse klaar (elke stand ≥ 6 blokken), dan krijg je één melding. Daarna draait die klasse op de winnaar en test het nog 1 op de 4 blokken een andere stand, zodat het verschuivingen blijft zien.

## 4. Installatie

1. Zorg dat packages aan staan in `configuration.yaml`:
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
2. Kopieer `packages/openquatt_flow_learning.yaml` naar `/config/packages/` en `custom_templates/oq_flow_learning.jinja` naar `/config/custom_templates/`.
3. Controleer de configuratie en **herstart** Home Assistant (de `integration`-sensoren hebben een herstart nodig).
4. Voeg de kaart toe: Dashboard → **Bewerken** → **Kaart toevoegen** → **Handmatig**, en plak `dashboard.yaml`. Alleen standaardkaarten.
5. Na de eerste start staat alles op **`Uit`** en staat de **proefstand** aan. Zet `select.openquatt_flow_control_mode` op `Flow Setpoint` als dat nog niet zo is.
6. Zet de modus op `Leren` om de keten te testen in de proefstand: je ziet blokken starten en eindigen in het logboek, maar de flow verandert niet en er wordt niets geleerd. Werkt dat, zet dan de proefstand uit.

![Dashboard](dashboard.png)

Getest op OpenQuatt v0.50.0 en Home Assistant 2026.11. Gebruikte firmware-entiteiten staan in `tests/openquatt_entities.txt`.

## 5. Bediening en instellingen

| Entiteit | Standaard | Betekenis |
|---|---|---|
| `input_select.oq_flow_learning_mode` | `Uit` | `Uit`: baseline terug, niets doen. `Leren`: standen testen. `Winnaar toepassen`: de winnaar van de verwachte klasse vasthouden, niets nieuws leren, wel bewaken. |
| `input_boolean.oq_flow_dry_run` | aan | Proefstand: de cyclus draait, maar de flow wordt niet gewijzigd en blokken tellen niet mee. |
| `input_number.oq_flow_min` / `_max` / `_step` | 500 / 1100 / 150 L/h | Het bereik van de standen. Minimaal 200 L/h. |
| `input_number.oq_flow_baseline` | 0 | Je normale flow. Bij 0 neemt het pakket bij de eerste keer `Leren` de huidige `number.openquatt_flow_setpoint` over. |
| `input_number.oq_flow_block_minutes` | 90 min | Duur van één blok. |
| `input_number.oq_flow_min_blocks` | 6 | Geldige blokken per stand voordat een winnaar mag worden gekozen. |
| `input_number.oq_flow_comfort_margin` | 0,5 K | Hoeveel de kamer onder het setpoint mag zakken. |
| `input_number.oq_flow_class_boundary_kw` | 3,2 kW | Grens tussen laag en hoog vermogen. |
| `input_number.oq_flow_ref_offset` | 25 K | Offset in de referentie-COP. |
| `input_text.oq_flow_extra_comfort` | leeg | Optioneel: extra kamers bewaken, bijvoorbeeld `sensor.slaapkamer_temperatuur=18, sensor.badkamer_temperatuur=19`. |
| `script.oq_flow_stats_reset` | — | Wist alle leerdata. |

De resultaten staan in `sensor.oq_flow_learning_winner` (attributen `tabel_laag`, `tabel_hoog`, `winnaar_laag`, `winnaar_hoog`) en de ruwe data in `sensor.oq_flow_learning_stats`. Leerdata blijft bewaard na een herstart, en omdat de sleutels de flow in L/h zijn, blijft oude data geldig als je het bereik verandert.

## 6. Veiligheid en terugzetten

- Het pakket schrijft alleen `number.openquatt_flow_setpoint`, via één script. Staat de flowregeling niet op `Flow Setpoint`, dan weigert het een teststand te zetten en krijg je één melding; de baseline terugzetten lukt altijd. Staat de flowregeling weer op `Flow Setpoint`, dan gaat de cyclus vanzelf verder. Zonder bekende baseline van minstens 200 L/h wordt er niets geleerd. `Manual PWM`, de koelflow en andere OpenQuatt-instellingen worden nooit aangeraakt.
- **Comfort:** zakt de kamer 20 minuten lang meer dan de marge onder het setpoint terwijl de stand lager is dan de baseline, dan gaat de baseline direct terug, telt het blok niet mee en wordt die stand 3 uur overgeslagen. Hetzelfde geldt voor de optionele extra kamers. Na een setpointwijziging pauzeert de comfortbewaking 2 uur. Is het al te koud, dan start er geen nieuw blok onder de baseline.
- **Lowflow-fout** of **koelen**: baseline direct terug, blok ongeldig. Na een lowflow-fout wordt die stand ook 3 uur overgeslagen.
- **Terug naar normaal:** zet de modus op `Uit`. De baseline-flow gaat terug. Daarna kun je de twee bestanden weghalen en HA herstarten.

## 7. Beperkingen

- Alleen de stroom die OpenQuatt zelf meet telt mee. Een **aparte verdeler- of vloerverwarmingspomp** wordt niet gemeten; als die harder moet werken bij een lagere primaire flow, zie je dat niet in de score.
- **Weersruis:** de referentie-COP haalt het grootste deel weg, maar wind, zon en vocht blijven ruis. Daarom zijn er meerdere blokken per stand nodig.
- **Tijd:** met 6 standen × 2 klassen × 6 blokken × 1,5 uur is dat ruim 100 uur geldige verwarming, in de winter ongeveer **1–2 weken**.
- Bij heel weinig warmtevraag (lange uit-tijden) worden veel blokken `te_kort_gedraaid`.

## 8. Verschil met de PoC

Deze versie vervangt het pakket volledig. Bestaande entiteiten van de PoC (zoals `input_boolean.oq_flow_learning_actief` en de `input_number.oq_n_*`/`oq_eta_*`-helpers) bestaan niet meer. Waarom:

1. De PoC rekende de warmte uit via een iPWM→flow-ijking van één specifieke pomp. Bij een andere pomp klopt die niet (bij ons gaf iPWM 50 een flow van 0). Nu meet het pakket met de energietellers van de firmware.
2. De teststanden waren iPWM-waarden voor die ene pomp. Nu zijn het L/h-standen die je zelf instelt.
3. De 90-minutentrigger gebruikte het ESPHome-domein `text_sensor.`, dat in Home Assistant niet bestaat, en ging dus nooit af.
4. De PoC zette `Manual PWM` aan en nooit meer terug. Nu blijft de flowregeling op `Flow Setpoint` en gaat bij `Uit` de baseline terug.
5. De automatische nulmeting uit de README zat niet in de code. Nu is de baseline gewoon je huidige flow, die altijd meedoet als stand.

Het idee — afwisselend testen in vaste blokken, scheiden per vermogensklasse, en pas een winnaar kiezen met een significantietoets — komt uit de PoC.

## Ontwikkelen

De macro's en de statische controles hebben tests:

```bash
uv run --group dev pytest -q
scripts/check-config.sh   # HA check_config tegen een tijdelijke config
```
