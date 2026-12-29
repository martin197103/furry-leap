# Furry Leap – plošinovka (Python / pygame)

Hrají liška Rusty a australská ovčačka Rosie (postava se volí na úvodní obrazovce šipkami).

**[▶ Hrát v prohlížeči](https://martin197103.github.io/furry-leap/)** – po načtení klikněte do stránky.
Verze pro Windows a Linux ke stažení: [Releases](https://github.com/martin197103/furry-leap/releases).

Port hry z kapitoly 5 knihy *Developing Games in Java* (David Brackeen, 2003).
Obrázky, mapy a zvuky pocházejí z originálu, kód je přepsaný do Pythonu.

## Spuštění
    pip install pygame
    python main.py                # okno 800x600
    python main.py --fullscreen   # celá obrazovka

## Ovládání
šipky vlevo/vpravo = běh, šipka dolů = přikrčit se a zabrzdit, mezerník = skok (čím déle držíš, tím výš), P = pauza / pokračovat, Ctrl+Q = konec.
Skokem na hlavu zneškodníš slimáka i mouchu, ze strany tě zabijí (mapa se načte znovu).
Hvězdy jsou bonus, srdíčko = další mapa, hudební nota zapne/vypne bicí.
Na mracích a větvích se dá stát; zespodu jimi proskočíš, šipka dolů + mezerník tě shodí o patro níž
(stejně seskočíš i z pohyblivé plošiny). Trampolína vystřelí vysoko. Pád pod spodní okraj mapy stojí život.

## Spuštění od určité úrovně
    python main.py --level 2      # rovnou do maps/map2.txt, bez úvodní obrazovky
    python main.py --level 3 --character rosie   # rovnou do map3 za Rosie (rusty = liška)

## Editor map
    python mapedit.py maps/map2.txt

Levé tlačítko pokládá vybranou věc z lišty dole, pravé maže. Šipky nebo WASD posouvají
pohled, Z přiblíží/oddálí, G zapne mřížku. Ctrl+S uloží, Ctrl+Z vrátí poslední tah,
F5 uloží a spustí hru od upravované úrovně. Ctrl+šipky mění velikost mapy
(vpravo přidá/ubere sloupec, nahoru/dolů přidá/ubere řádek nahoře).
Štětec AUTO kreslí zem: stačí kreslit hmotu, trávu a rohy dopočítá sám.
Žlutý pruh ukazuje sloupec, kde se objeví lišák.

## Soubory
| Python        | původní Java                                                    |
|---------------|-----------------------------------------------------------------|
| `main.py`     | GameCore, GameManager, InputManager (smyčka, vstup, kolize)     |
| `sprites.py`  | Animation, Sprite, Creature, Player, Fly, Grub, PowerUp         |
| `tilemap.py`  | TileMap, TileMapRenderer, ResourceManager                       |
| `mapedit.py`  | editor map (nový, v originále není)                             |
| `pixelfont.py`| vlastní pixelové písmo (nové)                                   |
| `audio.py`    | SoundManager, EchoFilter, MidiPlayer                            |

Další mapy: přidej `maps/map3.txt` (legenda je v komentářích na začátku map1.txt).
Dlaždice `tile_A.png`, `tile_B.png`, ... se načítají automaticky, dokud na sebe navazují.

Hlavička mapy (řádky začínající `#`) může nastavit vzhled úrovně:
- `# tileset: winter` nebo `treetop` – jiná sada terénu A–H (`tile_A_winter.png`, ...)
- `# layers: mountains forest` – vrstvy pozadí (také `snowmountains snowforest`, `clouds canopy`)
- `# horizon: 17` – na který řádek dosednou vrstvy pozadí (jinak na nejčastější povrch země)
- `# weather: snow` – sněžení

Znaky z úrovně 5: `P` mrak, `Q` větev, `=` plošina jezdící vodorovně, `:` svisle, `t` trampolína.

## Úrovně 1–5

**Úroveň 1: louka**: první úroveň z původní knižní hry, na rozkoukání.

![Úroveň 1](screenshots/level01.png)

**Úroveň 2: cihly a vosy**: delší cesta s bednami, notami a vosami.

![Úroveň 2](screenshots/level02.png)

**Úroveň 3: les a jeskyně**: les pod horami, cesta vede i jeskyní.

![Úroveň 3](screenshots/level03.png)

**Úroveň 4: zasněžené hory**: sníh, zajíci a koulející se sněhové koule.

![Úroveň 4](screenshots/level04.png)

**Úroveň 5: koruny stromů a nebe**: větve, mraky, jezdící plošiny a trampolíny.

![Úroveň 5](screenshots/level05.png)

## Úroveň 6: vodárna

![Úroveň 6, venku](screenshots/level06.png)

![Úroveň 6, uvnitř vodárny](screenshots/level06b.png)

Úroveň má dvě části. Venku (`maps/map6.txt`) se dojde k vodárně; u vrat se vrata otevřou a lišák vejde dovnitř.
Uvnitř (`maps/map6b.txt`) se stoupá po klikatém schodišti k oknům pod kopulí a zespodu stoupá voda.
Souhrn úrovně se ukáže až nahoře. Druhou část jde spustit i rovnou:
    python main.py --level 6b
Na rozcestí schodů (jedny vedou nahoru, druhé dolů) se nahoru jde se šipkou nahoru.

Hlavička mapy navíc:
- `# next: map6b` – kam se vejde vraty vodárny (`W` = levý dolní roh obrázku vodárny)
- `# backdrop: brick` – cihlová zeď místo nebe
- `# water: 0.05` – stoupající voda, rychlost v pixelech za ms (menší číslo = pomalejší)

Znaky: `/` `\` schody (stoupají doprava / doleva), `R` betonová podesta, `@` start hráče, `7` netopýr,
`8` pavouk (spouští se na vlákně až k hlavě toho, kdo jde pod ním), `u` okénko, `z` potrubí, `W` vodárna.

## Hudba a bicí
Hudba hraje přes `pygame.mixer.music`. Na Ubuntu potřebuje soundfont:
    sudo apt install fluid-soundfont-gm
Když MIDI nejde přehrát, hra běží dál bez hudby.

pygame neumí ztlumit jednu MIDI stopu jako Java. Proto jsou dva soubory
(`music.midi` s bicími a `music_nodrums.midi` bez nich, vyrobený skriptem
`make_nodrums.py`) a nota mezi nimi přepíná. Skladba se přitom rozběhne od začátku.

## Tabulka nejlepších skóre
Po GAME OVER nebo po dohrání všech úrovní se dobré skóre zapíše do tabulky (zadáš jméno).
Tabulka se ukládá do souboru `highscores.json` vedle `main.py`; na úvodní obrazovce ji ukáže klávesa H.
Smazáním souboru se tabulka vynuluje.

## Úroveň 7: noční bažina

![Úroveň 7](screenshots/level07.png)

Je tma, vidět je jen kolem lišáka. Světluška (`y`) světlo na pár vteřin zvětší; svítí i praporky, noty a cíl.
Mezi ostrůvky je bažinná voda (`~`) – kdo do ní spadne, utopí se. Leknín (`l`) se pod lišákem po chvíli
potopí, kláda (`-`) pluje po vodě sem a tam. Komáři (`q`, hejno tří) krouží na místě, sova (`h`) sedí na
větvi, a když jde lišák kolem, slétne do jeho výšky a přeletí nízko kus za něj. `r` je rákosí.

Hlavička mapy navíc:
- `# sky: night` – noční obloha s měsícem
- `# dark: 225` – tma (0 = žádná, 255 = úplná)
- `# tileset: swamp`, `# layers: nightforest swamptrees` – bažinná zem a stromy

## Úroveň 8: podzimní sad

![Úroveň 8](screenshots/level08.png)

Klidnější úroveň. Padá listí a občas zafouká vítr: nahoře se ukáže WIND se šipkou a poryv lišáka tlačí
do strany (proti větru jde pomaleji, po větru rychleji). Když jde lišák pod jabloní, jablko se zatřese a
spadne; kdo ho dostane do hlavy, je chvíli omráčený (život neztratí). Spadlé jablko se dá sebrat za 50 bodů.

Znaky: `T` jabloň (políčko, kde stojí kmen), `a` jablko v koruně, `n` dýně, `v` hromádka listí.
Hlavička: `# weather: leaves` – padající listí, `# wind: on` – poryvy větru, `# sky: autumn`,
`# tileset: autumn`, `# layers: autumnhills orchard`. Sílu větru nastavuje `WIND_SPEED` v `main.py`.

## Úroveň 9: zimní noc

![Úroveň 9](screenshots/level09.png)

Noc v zasněžených horách: tma, sněží, svítí jen pouliční lampy (`j`). Po sněhových svazích (`{` stoupá
doprava, `}` klesá doprava) lišák sjíždí a zrychluje, šipka dolů brzdí, do kopce jde pomaleji. S rozjezdem
z kopce doletí z můstku mnohem dál – přes dvě velké jámy to bez rozjezdu nejde. Rychlost sjíždění je
v `SLIDE_ACCEL`, `SLIDE_MAX` a `SLIDE_DECAY` v `main.py`.
Nad sjezdy visí z ledových převisů rampouchy (`Y` pod `O`). Utrhnou se s předstihem podle toho, jak rychle
lišák jede (`ICICLE_LEAD`), takže kdo nezabrzdí (šipka dolů), může je dostat přímo do hlavy.

## Úroveň 10: jarní louka po bouřce

![Úroveň 10](screenshots/level10.png)

Klidná úroveň na oddech. Louže (`_`) kloužou jako led. Duha je cesta, po které se dá chodit a zespodu jí
proskočit: `(` stoupá doprava, `)` klesá doprava, `S` je rovný vršek. Jedna duha vede přes rybníček (`~`),
na mraky s notami se dostaneš z vršku duhy nebo z trampolíny. Hlavička: `# sky: spring`.

## Úroveň 11: pod hladinou rybníka

![Úroveň 11](screenshots/level11.png)

Skoro celá úroveň je pod vodou. Pod hladinou lišák plave: mezerník = tempo nahoru, šipky nahoru/dolů =
plavat nahoru/dolů, do stran je pomalejší. U hladiny mezerník vyskočí na břeh. Pod vodou ubývá vzduch
(řada bublinek nahoře, posledních pár bliká červeně). Vzduch doplní hladina nebo bubliny z průduchů na dně
(`e`). Bez vzduchu přijde lišák o život. Dvěma tunely se k hladině nedostaneš, takže tam se dýchá
jen z průduchů. V hluboké jámě je nota.
Nové znaky: `d` řasy, `e` průduch, `i` ryba (plave sem a tam), `x` rak (leze po dně). Obojí se dá zašlápnout.
Hlavička: `# water_surface: 3` (řádek hladiny), `# tileset: riverbed`. Plavání a vzduch nastavíš
v `SWIM_SPEED`, `SWIM_STROKE`, `WATER_GRAVITY`, `AIR_MAX` a `BUBBLE_AIR` v `main.py`.

## Úroveň 12: noční lunapark

![Úroveň 12](screenshots/level12.png)

Lehčí úroveň v pološeru (`# dark: 170`, `# sky: night`). Barevné girlandy (`^`) svítí do tmy a blikají.
- `+` kolotoč: stojí na políčku, koníci jezdí dokola a poskakují. Na koníka se dá vyskočit a z jeho
  hřbetu doskočit výš (nota nad kolotočem).
- `&` houpačka: políčko je závěs, sedačka visí o 4 dlaždice níž. Každá houpačka je o čtvrt kyvu napřed před tou vlevo,
  houpačky v jedné řadě mají společný rám. Přes jámu se skáče ze sedačky na sedačku.
- `%` ruské kolo: políčko je střed, poloměr 4 dlaždice, 8 gondol. Na střechu gondoly se dá vyskočit
  a nechat se vyvézt nahoru (vysoká lávka s notou).
Rychlosti a velikosti atrakcí jsou ve třídě `Ride` v `sprites.py` (`SWING_*`, `WHEEL_*`, `HORSE_*`).

## Úroveň 13: finále na kopuli vodárny

![Úroveň 13](screenshots/level13.png)

Nejtěžší, závěrečná úroveň: lezení po vodárně zvenku až na vrchol kopule, za západu slunce a ve větru
(`# wind: on`; když fouká, je lepší se přikrčit a počkat). Cesta vede po lešení u přízemní budovy na
terasu, po parapetech oken a výtahem myčů oken (`:`) na prstenec kolem dříku, po lešení vpravo na římsu pod
nádrží, přes nádrž (drolící se prkna `L`) kolem horní římsy a po lávkách na kopuli k vlajce.
- `# bigtower: tower_big` – znak `W` nakreslí velkou vodárnu (18 x 50 dlaždic) místo malé.
- `# tileset: towerout` – sada přemaluje i jiné dlaždice než terén: `R` = kamenná římsa a parapet,
  `Q` = prkno lešení (shora průchozí). Funguje to pro libovolnou sadu: stačí obrázek `tile_<písmeno>_<sada>.png`.
- `# sky: sunset` – obloha při západu slunce.
Po dohrání se ukáže nová závěrečná obrazovka: Rusty a Rosie na vrcholu kopule při západu slunce.

### Odložená úroveň: větrná stráň (maps/zaloha/map9_vetrna_stran.txt)
Stejně krátká jako sad, ale těžší: bouřková obloha a silný vítr (`# wind: strong`). Poryvy jsou silnější,
delší a častější; proti větru se daleko nedoskočí, takže je lepší počkat, až nápis WIND zmizí.
Jámy, drolící se most, úzký sloup, plošiny, jabloně u okrajů jam a na konci orel.
Síla silného větru je v `WIND_STRONG` v `main.py`; `# sky: storm` = bouřková obloha.
Na zemi tlačí vítr slaběji; když se lišák přikrčí (šipka dolů), vítr ho neposune.
