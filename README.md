# Citizen Assistant Telemetry

A touch cockpit for a second screen, made for the Corsair Xeneon Edge
(2560 × 720). It shows live data from Star Citizen and sends the game's own
commands when you tap a button. It is separate from the Citizen Assistant
overlay, and the two can run side by side.

Unofficial and independent. Not endorsed or supported by RSI or Cloud Imperium
Games.

## Start

On GitHub, choose **Code > Download ZIP** and unpack it where you want to keep it.
You need Windows and Python 3.11 or newer from python.org.

1. Run `setup.bat` once. It uses the same `C:\scov` Python folder as the overlay
   and adds what is missing.
2. Run `run-demo.bat` to look around with made-up data, or `run.bat` to play.
3. In the game: **Options > Comms, FOIP, VR & Head Tracking**, at the end of the
   list:
   - **Game Telemetry**: Yes
   - **Game Telemetry Actions**: Yes, so the buttons work
   - **Game Telemetry Debug Info**: Yes for frame rate and ping (optional)
   - **Local Services Access**: leave it on Local Only
   - Click **Game Telemetry Passphrase** to copy it
4. In the app: **SETTINGS > GAME LINK > PASTE PASSPHRASE**.

Run the game in borderless mode, so touching the second screen can't minimise it.

A tap leaves the keyboard with the game and the mouse cursor where it was. If your
taps land on the wrong monitor, Windows has the touchscreen matched to the wrong one:
open **Control Panel > Tablet PC Settings > Setup** and follow the steps on screen.
Typing in a search box does borrow the keyboard until you leave the box.

## Tabs

- **Flight**: your ship and its shields, one flight instrument (compass, speed,
  boost, height, climb and G-force), power management, active contracts and fuel.
- **FPS** (on foot): your weapons and injuries on a turning figure, health, oxygen,
  food, water, air, suit buttons and emotes, active contracts and an event log.
- **MFD**: four displays. The arrows turn each one to another page, and the app
  remembers them.
- **Mining**: the ore you scanned and what is in it, whether your laser can break
  the rock, how much SCU of each material is in it, the ore on board with its
  quality, and every scan number with a search and stars for your targets.
- **Ore Finder**: every ore with its price and scan number, by ship, ROC or hand.
  Tap one for its best places, what to look for on Nyx I, refinery bonuses and what
  to bring.
- **Hauling**: the best trade routes for your hold and your money, with cost, profit,
  stock and time, and cargo contracts by rank.
- **Blueprints**: search by blueprint, contract or material, see every contract that
  awards it, and work out the stats for the quality of your materials. **HAVE**
  marks come from the overlay, which has to run to record new ones. Tap the count at
  the top to list only the ones you own.
- **Notes**: a page of your own notes, saved while you type, with buttons that add the
  time or where you are.
- **Keybinds**: your own bindings, read from the game's settings file, and 15
  buttons you can choose with the star.
- **Servers**: every server you joined, with the date, the time and how long you stayed,
  read from the log files the game keeps. It opens at the main menu.
  A server's name in words is taken from the game's own data when the game fills it in.
  Otherwise it is only shown as you join: with "Read the game screen" on, it is read at the main menu
  and kept, and nothing is read for it while you play; until then you see the server's number.

With **AUTO TAB** on, the app follows what you do. A tab you tap yourself stays
until the situation changes. In a mining ship, the Mining tab stays open while you
scan. Red buttons need to be held.

## Alerts

A banner, a tone and a spoken warning on every tab: incoming missile, pull up,
missile lock, hull critical, shields down, low fuel, doors open, low oxygen, food
or water, radiation and refinery order complete
(read from the game's log). Touch the banner to
silence it until it has passed. **SETTINGS > ALERTS** has the volume, a switch and
a test button for each one, and a choice between the app's own voice and the Windows one.

**Say the ore when I scan**, on the same page, names each rock once its scan number is
read. **VOICE ON** on the Mining tab is the same switch. It needs the **SCAN SIGNATURE**
box, uses the same volume, and keeps quiet during a red warning and in ships that do not mine.

The app's own voice was made on a computer with [Piper](https://github.com/OHF-voice/piper1-gpl)
and its "ljspeech" voice, which comes from public domain recordings.

The doors reminder has a **CLOSE DOORS** button. On the ground it only shows with the
engines on, so it stays quiet while you load.

## Repair, rearm and refuel

When you land, the Flight tab shows hull, countermeasures and fuel in place of
the speed. The game has no app command for these services, so **OPEN MOBIGLAS**
opens it and you finish in Vehicle Maintenance.

## Low oxygen, food and water

On the FPS tab, a tile flashes red when oxygen, food or water drops below 25%, or
when your body is colder than 34 °C. The line at the bottom left says it on every
tab, and also names a body hotter than 40 °C and radiation above 0.5 rad/s. All of
these except temperature also raise a warning.

## Weapons, injuries and contracts

The game's telemetry only has the contract you track. Your weapons, injuries and
other contracts come from `Game.log`, the text file the game writes while you
play. It is only read, and **SETTINGS > SCREEN READING** switches it off. The game
does not log every treatment, so tap an injury to clear it.

The log also names the exact contract, so the app can list its reputation and the
blueprints it can drop, with the ones you miss first; tap one to see how it is made.
Most pay is set by the game's servers and is in neither source. When you finish a
contract, the app remembers how much your balance rose and shows that as **PAID LAST
TIME**. If other money moved in the same seconds, it is not counted. After a patch,
download `game-contracts.json` and `game-blueprints.json` from
https://github.com/voidput/sc-gamedata-dumps and run
`python -m tools.contracts_import game-contracts.json game-blueprints.json`.

## Can you break it?

Set your laser and modules once on the Mining tab. The app reads the rock's mass and
resistance from your screen (**ROCK MASS** in **SETTINGS > SCREEN READING**) and shows
the laser power it takes. If you crafted your laser, hold it in the list and set how much
stronger it is than a standard one. Tap **ROCK ALONE** to switch to **WITH LASER** if the
resistance you see already includes your laser. The rule comes from players, not
from CIG, so treat it as a good estimate.

The **ROCK COMPOSITION** beside it uses the same area. Draw the box around the whole of the
game's SCAN RESULTS, from MASS down to the last line under COMPOSITION, and it shows the
SCU and quality of each material in the rock.

## Pips, scans and ore on board

The game doesn't share these with apps, so they are read from your screen once you turn on
**SETTINGS > SCREEN READING**. They only update while that display is in view.

**Pips** need no setting up: open Power Management on any ship display and the app looks
for it by itself. Weapons, engines and shields get their counts, with empty slots shown as
outlines, and the **AVAILABLE** strip shows how many pips no system is using. If a ship's display is not found, draw a
box around the whole of it with **POWER PIPS**.

For the rest, tap **SCAN SIGNATURE**, **ORE ON BOARD** or **ROCK MASS** and drag a box around
that part of the ship's display. Set the box again if the display moves on screen.

## Hauling

Prices and stock come from UEX, where players report them, and are fetched again when
they are over an hour old and the tab is open. **REFRESH** fetches them now. If the
overlay has newer prices saved, the app starts with those. The time of a run is an
estimate for a typical freighter. Always check the terminal before you buy.

The contracts aren't live: they are a list that players saved, from the
[SCHaulingPlanner](https://github.com/FSCSOFT-Official/SCHaulingPlanner) project (MIT
licence), and the Nyx I hauling contracts from the game's files.

## Notes

Tap the page and type on your keyboard. The keyboard goes to the notes until you tap
**DONE TYPING** or press Esc. On the first start the app copies the overlay's notes;
after that the two are separate, and the overlay's file is never changed.

## Frames per second

**FRAME RATE** counts the pictures Windows sends to the monitor the game is on, so generated
frames are included. It is read from Windows, not from the game. When the game isn't
the active window, you see the game's own number, which leaves generated frames out.
**SERVER RATE** and the game's own number need **Game Telemetry Debug Info**.

## Shield sides

The bubble around your ship shows the shields. A side that is stronger than the others
is drawn bigger, and the others get smaller.

Touch the front, back, left or right wall of the ring to move shields there. The
game has no app command for this, so it presses your in-game key. Set a keyboard
key for each **Shield raise level** binding, next to any stick button you use, and
turn on key presses in **SETTINGS > CONTROLS**, which
also lists the keys that are still missing.

## Power − and +

The game can switch systems on and off for an app, but has no command for more or
less power, and doesn't report how the power is split. The − and + buttons
therefore press your in-game keys (F5, F6 and F7 unless you changed them).

This is off until you turn it on in **SETTINGS > CONTROLS**. One tap presses the key once, and only
while Star Citizen is the active window. CIG's telemetry licence covers its own
documented commands and not key presses, so using this is your decision.

## Updates

**SETTINGS > ABOUT > CHECK FOR UPDATE** looks for a newer version here on GitHub.
Tap it again to install it; the app restarts by itself and keeps your settings. It
also looks once each time it starts, and never installs anything without your tap.

## Your data

- Game data stays on this PC. Nothing is recorded or uploaded.
- The passphrase is stored encrypted for your Windows account.
- The Mining and Ore Finder tabs download ore locations from scminer.rocks. That site sees a
  normal web request, with nothing from your game in it.
- The Hauling tab asks api.uexcorp.uk for prices and GitHub for the contract list.
  Neither gets anything about you or your game.
- Looking for an update asks GitHub for the version number, and sends nothing about
  you or your game.
- If you turn on screen reading, only the game's window and the boxes you drew are read, and the
  pictures are not kept.
- Settings are in `Citizen Assistant Telemetry` in your AppData folder.

## Star Citizen's rules

CIG's telemetry licence allows free apps like this to show the telemetry and to send
its documented commands when you tap. These parts are outside that licence, and CIG
has not said whether they are allowed:

- **Key presses** for power and shield sides. Off until you turn them on.
- **Screen reading.** Off until you turn it on or draw a box.
- **Reading the game's log file** for weapons, armour, injuries and contracts. The
  file is only read. On by default; turn it off in **SETTINGS**.

Using them is your decision. To stay strictly within the licence, leave all three off.

## Limits

- The telemetry doesn't report rocks, weapons, injuries by limb or power levels, so
  they come from the log file or your screen.
- The game reports a shield side as 100% at most. A side with extra shields shows as
  bigger because the others drop, not as more than 100%.
- The 3D ships, armour and guns are shapes made for this app, not the game's
  own models. Fourteen ships have a shape of their own; the rest are drawn by type.
- The 3D holograms need a graphics card and the PySide6-Addons package. Without them you
  get the older flat drawing.
- The figure follows the log file: the weight of each armour piece, the kind of
  helmet, backpack and gun, and the scope, suppressor and light on a gun. Colours and
  exact armour sets are not shown.
- The game sends one missile light. This app takes amber as a lock and red as an
  incoming missile. That reading has not been confirmed in flight.
- CIG can change the telemetry in any patch.

Questions or problems: https://github.com/fishtaco7/citizen-assistant-telemetry/issues

## Tests

    C:\scov\Scripts\python.exe -m unittest discover tests

`proto/` holds CIG's telemetry definitions with their licence.
