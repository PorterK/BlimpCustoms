# BlimpCustoms

Custom 3D items and seasonal decoration packs for Paper 26.4.1 powered by a custom Minecraft resource pack (`item_model` components) and paired `ItemDisplay` + `Interaction` entities.

## Download

- **[⬇ BlimpCustoms.jar (latest build)](https://github.com/PorterK/BlimpCustoms/releases/download/latest/BlimpCustoms.jar)**
- **[⬇ BlimpCustoms-resourcepack.zip (latest resource pack)](https://github.com/PorterK/BlimpCustoms/releases/download/latest/BlimpCustoms-resourcepack.zip)**

Requires **Paper 26.4.1** running on **Java 25**.

## Installation

### 1. Install the Plugin
1. Download **[BlimpCustoms.jar](https://github.com/PorterK/BlimpCustoms/releases/download/latest/BlimpCustoms.jar)**.
2. Drop it into your server's `plugins/` folder and restart the server.

### 2. Install the Resource Pack (Required to See Custom 3D Models)

**Option A — Automatic Server Push (Recommended)**
Out of the box, `plugins/BlimpCustoms/config.yml` is preconfigured to prompt joining players to load the latest pack automatically:

```yaml
resource-pack:
  send-on-join: true
  required: false
  url: "https://github.com/PorterK/BlimpCustoms/releases/download/latest/BlimpCustoms-resourcepack.zip"
  sha1: "" # Optional: paste the SHA-1 from the release notes for strict cache busting
```

Players can also re-apply the pack anytime with `/blimp pack`. If you self-host the ZIP, replace `url` with your own direct HTTPS link and run `/blimp reload`.

**Option B — Manual Client Install**
1. Download **[BlimpCustoms-resourcepack.zip](https://github.com/PorterK/BlimpCustoms/releases/download/latest/BlimpCustoms-resourcepack.zip)**.
2. In Minecraft, open **Options → Resource Packs → Open Pack Folder** and drop the ZIP inside.
3. Move **BlimpCustoms** to the **Selected** column and click **Done**.
*(If you prefer manual installs only, set `resource-pack.send-on-join: false` in `config.yml`.)*

## Christmas Pack Items

| Item ID | Name | Placement | Special Behavior |
|---|---|---|---|
| `christmas_tree` | Christmas Tree | Floor (8-way yaw) | Emits warm light (`LIGHT` level 12); right-click to toggle a 10-song shuffled note-block Christmas jukebox (~8 min full-form playlist) |
| `christmas_gift` | Christmas Gift (Random) | Floor (8-way yaw) | Places 1 of 10 unique gift models at random (like paintings!); right-click a placed gift with an item to wrap a surprise inside |
| `holiday_wreath` | Holiday Wreath | Wall (4-way) | Subtle festive glow (`LIGHT` level 5) |
| `string_lights` | Festive String Lights | Wall / Eave (4-way, tileable) | Emits bright warm light (`LIGHT` level 15), soft colored wall-wash & bulb halos (red, green, amber, blue, warm white), and subtle colored twinkle particles |
| `festive_snowman` | Festive Snowman | Floor (8-way yaw) | Snow & sparkle placement particles |
| `wreath_door` | Festive Wreath Door | Doorway (4-way, 1×2) | Right-click to swing open/closed smoothly around its hinge |

All 10 gift styles can also be placed directly by ID (`gift_red`, `gift_green`, `gift_blue`, `gift_gold`, `gift_plaid`, `gift_peppermint`, `gift_purple`, `gift_kraft`, `gift_stack`, `gift_trio`) or picked from `/blimp`.

### Christmas Tree Music Box Playlist (Shuffled)
1. *Jingle Bells*
2. *Jingle Bell Rock*
3. *Rudolph the Red-Nosed Reindeer*
4. *Have a Holly Jolly Christmas*
5. *White Christmas*
6. *Frosty the Snowman*
7. *O Christmas Tree*
8. *We Wish You a Merry Christmas*
9. *Silent Night*
10. *Deck the Halls*

## Survival Crafting Recipes

All 6 primary items are craftable in survival and automatically unlock in each player's Recipe Book on join (toggle under `recipes:` in `config.yml`):

| Result | Qty | Shaped Pattern | Ingredients |
|---|---:|---|---|
| **Christmas Tree** | 1 | ` G ` / `STS` / `SPS` | `G` Gold Ingot, `S` Spruce Leaves, `T` Torch, `P` Flower Pot |
| **Christmas Gift (Random)** | 2 | ` S ` / `PWP` / `PPP` | `S` String, `P` Paper, `W` Any Wool |
| **Holiday Wreath** | 1 | `SBS` / `S S` / `SRS` | `S` Spruce Leaves, `B` Sweet Berries, `R` Red Wool |
| **Festive String Lights** | 4 | `SSS` / `GRG` | `S` String, `G` Glowstone Dust, `R` Redstone |
| **Festive Snowman** | 1 | ` H ` / `CSR` / ` S ` | `H` Black Wool, `C` Carrot, `S` Snow Block, `R` Red Wool |
| **Festive Wreath Door** | 1 | ` B ` / `SDS` / ` R ` | `B` Sweet Berries, `S` Spruce Leaves, `D` Spruce Door, `R` Red Wool |

## Commands

| Command | Permission | Default |
|---|---|---|
| `/blimp` or `/blimp menu` — open the custom item catalog GUI | `blimpcustoms.catalog` | op |
| `/blimp give <item> [player] [amount]` — give a custom item | `blimpcustoms.admin` | op |
| `/blimp list` — list all custom item IDs | — | everyone |
| `/blimp pack` — re-send the custom resource pack | — | everyone |
| `/blimp reload` — reload `config.yml` and recipes | `blimpcustoms.admin` | op |

Aliases: `/bc`, `/customs`, `/christmas`, `/xmas`.

## Configuration

`plugins/BlimpCustoms/config.yml`:

```yaml
resource-pack:
  send-on-join: true
  required: false
  url: "https://github.com/PorterK/BlimpCustoms/releases/download/latest/BlimpCustoms-resourcepack.zip"
  sha1: ""
  prompt: "<#4FC3F7>BlimpCustoms</#4FC3F7> <gray>adds custom 3D items and seasonal decorations!</gray>"

decorations:
  emit-light: true
  particles: true
  wrappable-gifts: true
  tree-music: true
  tree-music-volume: 0.75
  disabled-worlds: []

recipes:
  enabled: true
  unlock-on-join: true
```

## Building

```sh
./gradlew build    # needs JDK 25
# -> build/libs/BlimpCustoms-<version>.jar
# -> build/libs/BlimpCustoms-resourcepack-<version>.zip
```

Validate all resource pack models or regenerate interactive 3D previews:

```sh
python3 tools/validate_pack.py
node tools/build_showcase.mjs
node tools/build_inventory_preview.mjs
```

GitHub Actions builds every push, runs unit tests, executes a live Paper 26.4.1 self-test (`-Dblimpcustoms.selftest=true`), and publishes both `BlimpCustoms.jar` and `BlimpCustoms-resourcepack.zip` to the **latest** release (and versioned releases on `v*` tags).
