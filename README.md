🇬🇧 English | [🇳🇱 Nederlands](README.nl.md)

# Self-Learning Flow Optimization for OpenQuatt
https://github.com/OpenQuatt/OpenQuatt

## Introduction
A heat pump transfers its heat to the water circulating through your radiators or underfloor heating (UFH). The speed of that water flow (in liters per hour) directly affects supply temperature and electricity consumption:
- **Water flows more slowly:** Putting the same thermal power into less water per hour increases the temperature rise ($\Delta T = \frac{P}{\dot{m} \cdot c}$). This directly pushes up the supply temperature ($T_{supply}$) and condenser pressure—even at minimum compressor speed (30 Hz).
- **Water flows more quickly:** $T_{supply}$ stays lower, but the circulation pump consumes more electricity and water returns warmer to the heat pump, reducing heat-exchanger subcooling.

Every home has a unique hydraulic layout—radiators, underfloor heating, or a hybrid mix—so a single fixed flow setting is rarely optimal for every installation. This Proof of Concept (PoC) lets Home Assistant **measure and learn** which flow rate achieves the highest whole-system efficiency across complete operating cycles.

---

## 1. Problem Statement & Motivation (Radiators, UFH & Hybrid Mix)
In hydronic heat pump systems, heat output depends on the mean water temperature ($T_{mean} = \frac{T_{supply} + T_{return}}{2}$). Therefore, a larger temperature drop ($\Delta T = T_{supply} - T_{return}$) always requires a higher supply temperature ($T_{supply}$) for the same heat output.

The optimal $\Delta T$ window and hydraulic behavior vary by emitter type:

| Emitter Type | Typical Optimal $\Delta T$ | Thermal & Hydraulic Behavior |
| :--- | :--- | :--- |
| **Radiators only** | **5.0 – 6.5 K** | Radiators have relatively low water volume. Too low flow (high $\Delta T$) reduces turbulence in the plate heat exchanger and radiators; too high flow increases cubic pump power and lowers liquid subcooling. |
| **Underfloor Heating (UFH) only** | **3.0 – 5.0 K** | UFH has a large heat-exchange surface and high thermal mass, operating at low supply temperatures (28–35 °C). Higher flow keeps the floor surface uniform and lowers condenser pressure, provided pump power remains low. |
| **Hybrid Mix (Radiators + UFH)** | **4.5 – 6.0 K** *(primary loop)* | Radiators dictate the required supply temperature. A mixing manifold with a secondary pump decouples primary and secondary flows, causing $T_{return}$ to rise rapidly if primary flow is too high. |

Because pipe resistance, pump curves, and emitter surfaces differ per home, a single hardcoded $\Delta T$ target in firmware cannot be optimal for every installation.

---

## 2. What this version does

> This is a rewrite of the original proof of concept. See [Differences from the PoC](#8-differences-from-the-poc) for what changed and why.

The package takes turns testing a few **flow settings in L/h**. It holds each setting for a fixed **block** of 90 minutes (configurable). At the end of the block it measures how efficiently the heat pump ran during that time. After enough blocks per setting you know which flow works best in your house.

- Flow is set through `number.openquatt_flow_setpoint` in the firmware's **`Flow Setpoint`** mode. OpenQuatt's own PI controller keeps the pump at that flow. No per-pump calibration is needed, and `Manual PWM` is never used.
- You choose the range: minimum, maximum and step in L/h (default 500–1100, step 150). Your current flow (the **baseline**) always takes part as one of the settings.
- Results are kept separately for **low** and **high** power (boundary 3.2 kW averaged over the block by default), because the best flow can differ with the heat demand.

## 3. The score

Per block:

$$\text{COP}_{block} = \frac{\Delta E_{heat}}{\Delta E_{electric}}$$

from the firmware's cumulative energy counters, and

$$\text{COP}_{ref} = \frac{T_{room} + \text{offset} + 273.15}{T_{room} + \text{offset} - T_{outdoor}}$$

using the time-weighted average room and outdoor temperature over the block (offset 25 K by default).

$$\text{score} = \frac{\text{COP}_{block}}{\text{COP}_{ref}} \times 100$$

The reference removes most of the weather effect: in colder weather the COP drops by itself, and so does the reference. Higher is more efficient. The score is not a percentage of an "ideal" heat pump; only compare scores from the same installation.

**When does a block count?** Only if everything checks out:

| Invalid reason | When |
|---|---|
| `herstart` | HA restarted during the block |
| `proefstand` | the block ran (partly) in dry-run mode (the flow was not really changed) |
| `bron_weg` | a measurement (room or outside temperature, an energy counter or the flow) became unavailable |
| `koelen` | the heat pump switched to cooling (CM5) |
| `lowflow` | the firmware reported a low-flow fault |
| `setpoint_gewijzigd` | the room setpoint changed during the block |
| `comfort` | the room got too cold (see Safety) |
| `te_weinig_energie` | less than 0.1 kWh electricity or no usable reading |
| `te_kort_gedraaid` | the heat pump was heating less than 70% of the block |
| `flow_afwijking` | the measured flow averaged more than 15% away from the setting |
| `modus_gewijzigd` | the mode changed during the block |

Defrosts count: they are part of the real efficiency.

Blocks in `Winnaar toepassen` are never learned from. A setting that fails three times on `flow_afwijking`, `lowflow` or `comfort` (and more often than it succeeded) is treated as **unreachable**: it is no longer chosen and doesn't hold up "class complete". The baseline itself is never marked unreachable.

**Winner.** Per class, the package keeps the number of blocks, the mean and the spread per setting (Welford). A setting only wins when it and the baseline both have at least 6 valid blocks, and its mean is above the baseline's by more than $1.5 \cdot \sqrt{SE_b^2 + SE_k^2}$. Otherwise the baseline stays the winner. When a class is complete (every setting ≥ 6 blocks) you get one notification. That class then runs on its winner and still tests another setting 1 in 4 blocks, so it keeps noticing shifts.

## 4. Installation

1. Make sure packages are enabled in `configuration.yaml`:
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
2. Copy `packages/openquatt_flow_learning.yaml` to `/config/packages/` and `custom_templates/oq_flow_learning.jinja` to `/config/custom_templates/`.
3. Check the configuration and **restart** Home Assistant (the `integration` sensors need a restart).
4. Add the card: Dashboard → **Edit** → **Add card** → **Manual**, and paste `dashboard.yaml`. Standard cards only.
5. After the first start everything is **`Uit`** (off) and **dry-run** is on. Set `select.openquatt_flow_control_mode` to `Flow Setpoint` if it isn't already.
6. Set the mode to `Leren` (learn) to test the chain in dry-run: you'll see blocks start and end in the logbook, but the flow doesn't change and nothing is learned. When that works, turn dry-run off.

![Dashboard](dashboard.png)

Tested on OpenQuatt v0.50.0 and Home Assistant 2026.11. The firmware entities it uses are listed in `tests/openquatt_entities.txt`.

## 5. Controls and settings

| Entity | Default | Meaning |
|---|---|---|
| `input_select.oq_flow_learning_mode` | `Uit` | `Uit` (off): baseline back, do nothing. `Leren` (learn): test settings. `Winnaar toepassen` (apply winner): hold the winner for the expected class, learn nothing new, keep guarding. |
| `input_boolean.oq_flow_dry_run` | on | Dry-run: the cycle runs, but the flow isn't changed and blocks don't count. |
| `input_number.oq_flow_min` / `_max` / `_step` | 500 / 1100 / 150 L/h | The range of settings. At least 200 L/h. |
| `input_number.oq_flow_baseline` | 0 | Your normal flow. At 0, the package takes the current `number.openquatt_flow_setpoint` the first time you start `Leren`. |
| `input_number.oq_flow_block_minutes` | 90 min | Length of one block. |
| `input_number.oq_flow_min_blocks` | 6 | Valid blocks per setting before a winner may be chosen. |
| `input_number.oq_flow_comfort_margin` | 0.5 K | How far the room may drop below the setpoint. |
| `input_number.oq_flow_class_boundary_kw` | 3.2 kW | Boundary between low and high power. |
| `input_number.oq_flow_ref_offset` | 25 K | Offset in the reference COP. |
| `input_text.oq_flow_extra_comfort` | empty | Optional: guard extra rooms, for example `sensor.bedroom_temperature=18, sensor.bathroom_temperature=19`. |
| `script.oq_flow_stats_reset` | — | Clears all learned data. |

Results are in `sensor.oq_flow_learning_winner` (attributes `tabel_laag`, `tabel_hoog`, `winnaar_laag`, `winnaar_hoog`) and the raw data in `sensor.oq_flow_learning_stats`. Learned data survives a restart, and because the keys are the flow in L/h, old data stays valid when you change the range.

## 6. Safety and going back

- The package only writes `number.openquatt_flow_setpoint`, through one script. If flow control isn't in `Flow Setpoint` mode it refuses to set a test setting and you get one notification; putting the baseline back always works. As soon as flow control is back on `Flow Setpoint` the cycle continues by itself. Without a known baseline of at least 200 L/h nothing is learned. `Manual PWM`, the cooling flow and other OpenQuatt settings are never touched.
- **Comfort:** if the room stays more than the margin below the setpoint for 20 minutes while the setting is below the baseline, the baseline goes back immediately, the block doesn't count and that setting is skipped for 3 hours. The same goes for the optional extra rooms. After a setpoint change the comfort guard pauses for 2 hours. While the room is already too cold, no new block starts below the baseline.
- **Low-flow fault** or **cooling**: baseline back immediately, block invalid. After a low-flow fault that setting is also skipped for 3 hours.
- **Back to normal:** set the mode to `Uit`. The baseline flow goes back. You can then remove the two files and restart HA.

## 7. Limitations

- Only electricity measured by OpenQuatt counts. A **separate manifold or underfloor pump** isn't measured; if it has to work harder at a lower primary flow, the score won't show it.
- **Weather noise:** the reference COP removes most of it, but wind, sun and humidity remain noise. That's why several blocks per setting are needed.
- **Time:** 6 settings × 2 classes × 6 blocks × 1.5 hours is over 100 hours of valid heating, roughly **1–2 weeks** in winter.
- With very low heat demand (long off periods) many blocks end as `te_kort_gedraaid`.

## 8. Differences from the PoC

This version replaces the package completely. Entities from the PoC (such as `input_boolean.oq_flow_learning_actief` and the `input_number.oq_n_*`/`oq_eta_*` helpers) no longer exist. Why:

1. The PoC calculated heat through an iPWM→flow calibration of one specific pump. On another pump that doesn't hold (on ours iPWM 50 gave a flow of 0). The package now measures with the firmware's energy counters.
2. The test settings were iPWM values for that one pump. They are now L/h settings you choose.
3. The 90-minute trigger used the ESPHome domain `text_sensor.`, which doesn't exist in Home Assistant, so it never fired.
4. The PoC switched to `Manual PWM` and never switched back. Flow control now stays in `Flow Setpoint`, and `Uit` restores the baseline.
5. The automatic baseline calibration described in the README wasn't in the code. The baseline is now simply your current flow, which always takes part as a setting.

The idea — alternate testing in fixed blocks, separate power classes, and only pick a winner after a significance test — comes from the PoC.

## Development

The macros and static checks have tests:

```bash
uv run --group dev pytest -q
scripts/check-config.sh   # HA check_config against a temporary config
```
