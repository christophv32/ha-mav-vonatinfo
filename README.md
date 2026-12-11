# MÁV Vonatinfó – Home Assistant integráció

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Validate](https://github.com/christophv32/ha-mav-vonatinfo/actions/workflows/validate.yml/badge.svg)](https://github.com/christophv32/ha-mav-vonatinfo/actions/workflows/validate.yml)

Egy állomás következő induló vonatait mutatja késéssel és vágánnyal, a MÁV nyilvános [vonatinfo.mav.hu](https://vonatinfo.mav.hu/) oldala alapján. A [MÁVINFORM](https://www.mavcsoport.hu/mavinform) híreiből jelzi, ha gond van a vonalon. Ha célállomást is megadsz, csak azokat a vonatokat látod, amelyek oda is eljutnak, a várható érkezési idővel együtt. Dashboard-kártya is jár hozzá, külön telepítés nélkül.

![MÁV Vonatinfó kártya](images/card.png)

BKK-kijelző stílusban is kérheted ([részletek](#bkk-stílusok)): `style: bkk_led` és `style: bkk_futar`

<p>
  <img src="images/card-bkk-led.png" alt="style: bkk_led" width="49%">
  <img src="images/card-bkk-futar.png" alt="style: bkk_futar" width="49%">
</p>

> ⚠️ **Nem hivatalos integráció.** A MÁV-hoz semmilyen formában nem kötődik. A vonatinfó oldal belső, nem dokumentált végpontját használja, ami bármikor megváltozhat. A frissítés legfeljebb 5 percenként történik, és csak a megadott időablakban. Ha a MÁV kéri, a projektet leveszem.

## Tudnivalók

- **Honnan → hova:** a vonatinfó csak a végállomást mutatja, a köztes megállókat nem. Ezért célállomás megadásakor az integráció mindkét állomás tábláját lekéri, és vonatszám alapján párosítja őket. Így például a Budapest-Nyugati → Fót irányban csak a Fóton is megálló vonatok jelennek meg.
- **Késés:** a vonatinfó által közölt várható indulás és a menetrend szerinti idő különbsége.
- **Viszonylatjelzés (S70, G43 stb.):** a forrás nem tartalmazza, ezért a kártya alapból a vonat típusát mutatja (személy, zónázó, IC, nevesített vonatok). A saját vonataidhoz a kártya `lines` beállításával megadhatod a jelzést (lásd lent).
- **Napváltás:** az állomás táblája az aktuális napra szól, éjfél után az új nap vonatai jelennek meg.
- **MÁVINFORM:** a MÁV hírfolyamából (a legutóbbi kb. 10 hír) azokat mutatja, amelyek címe a megadott állomásnevek vagy kulcsszavak valamelyikével kezdődő szót tartalmaz. A „Cegléd” így a „ceglédi vonalon” alakot is megtalálja. A budapesti végállomásokat alapból nem figyeli, mert szinte minden hírben szerepelnek. A vonalszámokat (pl. `S70`, `Z50`) érdemes kulcsszóként megadni. A hírfolyamot legfeljebb 10 percenként kérdezi le.

## Telepítés

### HACS-szal (ajánlott)

1. HACS → jobb felső ⋮ menü → **Custom repositories**
2. Repository: `https://github.com/christophv32/ha-mav-vonatinfo`, Type: **Integration**
3. Keresd meg a **MÁV Vonatinfó**-t, és telepítsd.
4. Indítsd újra a Home Assistantet.

### Kézzel

Másold a `custom_components/mav_vonatinfo` mappát a Home Assistant `config/custom_components/` mappájába, majd indítsd újra.

## Beállítás

**Settings → Devices & services → Add integration → MÁV Vonatinfó**

| Mező | Leírás |
| --- | --- |
| Indulási állomás | Pontosan úgy, ahogy a vonatinfó keresőjében szerepel, pl. `Budapest-Nyugati` |
| Célállomás (opcionális) | Pl. `Fót`. Ha megadod, csak az oda is eljutó vonatok jelennek meg, érkezési idővel. |
| Megjelenített vonatok száma | 1–10 |
| Frissítés gyakorisága | 5–60 perc, alapérték 5 |
| Lekérdezés ettől / eddig | Ezen az időablakon kívül nincs lekérdezés (pl. 05:00–23:00) |
| Lekérdezés ezeken a napokon | Kijelölhető, mely napokon frissüljön (alapból minden nap). Pl. csak hétköznap, csak hétvégén, vagy hétfőtől szombatig |
| MÁVINFORM kulcsszavak | Vesszővel elválasztva, pl. `S70, Z70, Göd` (opcionális) |
| MÁVINFORM: ennél frissebb hírek | Órában, alapérték 6; `0` = kikapcsolva |

Egy útvonal egy bejegyzés. Ha oda- és visszairányt is figyelnél, add hozzá kétszer, fordított állomásokkal (pl. reggelre és délutánra külön időablakkal). A beállítások utólag is módosíthatók az integráció **Configure** gombjával.

## Entitások

Útvonalanként három entitás jön létre:

| Szenzor | Állapot | Attribútumok |
| --- | --- | --- |
| **Következő indulás** | A következő vonat várható indulása (időbélyeg) | `departures` lista: `train_number`, `train_type`, `departure`, `departure_expected`, `delay`, `platform`, `destination`, `arrival`, `arrival_expected` |
| **Következő vonat késése** | A következő vonat késése percben | vonatszám, típus, menetrend szerinti és várható indulás |
| **Zavar a vonalon** (binary sensor) | `on`, ha van friss, az útvonalat érintő MÁVINFORM-hír | `title`, `link`, `published`, `keywords`, `news` lista |

A Következő indulás szenzor `news` attribútumában is benne vannak a releváns hírek, ezt használja a kártya.

## Dashboard-kártya

A kártyát az integráció automatikusan betölti, nem kell külön erőforrásként felvenni. A kártyaválasztóban **MÁV Vonatinfó** néven találod, vagy kézzel:

```yaml
type: custom:mav-vonatinfo-card
entity: sensor.budapest_nyugati_fot_kovetkezo_indulas
title: Reggeli vonatok      # opcionális
max_rows: 4                 # opcionális, alap: 5
show_platform: true         # opcionális
show_news: true             # opcionális, MÁVINFORM-hírek a lista alatt
show_header: true           # opcionális, false = a fejléc (cím és frissítési idő) elrejtése
show_background: true       # opcionális, false = átlátszó kártya (háttér, keret és árnyék nélkül)
style: default              # opcionális: default | bkk | bkk_led | bkk_futar (lásd lent)
lines:                      # opcionális: viszonylatjelzés vonatszám vagy indulási idő szerint
  "2510": S71
  "07:50": G71
```

A `lines` alatt vonatszámot (pl. `"2510"`) vagy menetrend szerinti indulási időt (pl. `"07:50"`) adhatsz meg. Az idézőjel fontos, különben a YAML számként vagy időként értelmezi. A jelvény színe a jelzés első betűjéhez igazodik: G = narancs, S = kék, Z = zöld. Ahol nincs megadva jelzés, a kártya a vonat típusát mutatja.

Az entitás pontos nevét az integráció eszközoldalán találod.

### BKK-stílusok

A `style` opcióval a kártya BKK-kijelzőnek is öltözhet:

| `style` | Kinézet |
|---|---|
| `default` | a megszokott Home Assistant-kártya |
| `bkk` | sötét sorok, fehér körvonalas szöveg, átlátszó háttér (a régi `bkk_style: true` is ezt adja) |
| `bkk_led` | narancssárga LED-es megállói kijelző: vonal, irány, indulásig hátralévő percek, a MÁVINFORM-hír futószövegként |
| `bkk_futar` | kék FUTÁR utastájékoztató képernyő: állomásnév és óra, váltakozó színű sorok, percek, vágány, hír futósávban |

A két kijelzős stílust a BKK valódi kijelzői ihlették:

| Eredeti BKK-kijelző | A kártya |
|---|---|
| ![BKK LED-es megállói kijelző](images/bkk-led-kijelzo.jpg) | ![style: bkk_led](images/card-bkk-led.png)<br>`style: bkk_led` |
| ![BKK FUTÁR utastájékoztató képernyő](images/bkk-futar-kijelzo.jpg) | ![style: bkk_futar](images/card-bkk-futar.png)<br>`style: bkk_futar` |

```yaml
type: custom:mav-vonatinfo-card
entity: sensor.budapest_nyugati_fot_kovetkezo_indulas
style: bkk_futar
lines:
  "2510": S70
```

A két kijelzős stílusban:

- az idő percben számol vissza (`9'`); ami egy órán túl indul, annak az indulási idejét látod (`09:03`);
- a most induló vonatnál villog a jelzés: LED-en nyíl, FUTÁR-on két zöld pötty;
- késésnél a percek már a várható indulásra vonatkoznak, mellette `+5` jelzi a késést;
- a `title` az állomásnév helyére kerül, a `show_header: false` elrejti a fejlécet (és a LED-es lábsort);
- a `show_platform: false` a FUTÁR-on elrejti a vágány oszlopot.

## Példa: értesítés késésről

```yaml
alias: Vonat késik
triggers:
  - trigger: numeric_state
    entity_id: sensor.budapest_nyugati_fot_kovetkezo_vonat_kesese
    above: 3
actions:
  - action: notify.notify
    data:
      title: "🚆 Vonatkésés"
      message: >-
        A {{ state_attr(trigger.entity_id, 'departure') }}-es vonat
        +{{ states(trigger.entity_id) }} percet késik,
        várható indulás: {{ state_attr(trigger.entity_id, 'departure_expected') }}.
```

## Példa: értesítés MÁVINFORM-hírről

```yaml
alias: Zavar a vonalon
triggers:
  - trigger: state
    entity_id: binary_sensor.budapest_nyugati_fot_zavar_a_vonalon
    to: "on"
  - trigger: state
    entity_id: binary_sensor.budapest_nyugati_fot_zavar_a_vonalon
    attribute: title
conditions:
  - condition: state
    entity_id: binary_sensor.budapest_nyugati_fot_zavar_a_vonalon
    state: "on"
actions:
  - action: notify.notify
    data:
      title: "🚆 MÁVINFORM"
      message: "{{ state_attr('binary_sensor.budapest_nyugati_fot_zavar_a_vonalon', 'title') }}"
```

## Hibakeresés

- **„Az állomás nem található”:** ellenőrizd az állomásnév pontos írásmódját a vonatinfo.mav.hu keresőjében (kötőjelek, ékezetek).
- **Nincs vonat a listában:** nézd meg, hogy benne vagy-e a beállított időablakban, és hogy a célállomás valóban az útvonalon van-e.
- Részletes napló:

  ```yaml
  logger:
    logs:
      custom_components.mav_vonatinfo: debug
  ```

---

## English

Unofficial Home Assistant integration showing upcoming departures (with delay and platform) for a Hungarian railway station, based on the public vonatinfo.mav.hu board. Optionally filter to trains that also call at a destination station. Includes a bundled Lovelace card (`custom:mav-vonatinfo-card`). Install via HACS as a custom repository (category: Integration), then add it under Settings → Devices & services. Polling is limited to once every 5 minutes at most. If MÁV asks, the project will be taken down.

## Licenc

MIT
