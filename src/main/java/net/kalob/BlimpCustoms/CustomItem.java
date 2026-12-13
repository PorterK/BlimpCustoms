package net.kalob.BlimpCustoms;

import org.bukkit.Material;
import org.bukkit.NamespacedKey;

import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.random.RandomGenerator;

/**
 * Catalog of all custom 3D Christmas items backed by the BlimpCustoms resource pack.
 * Each concrete model maps 1-to-1 to {@code assets/blimpcustoms/items/<modelId>.json}.
 * {@link #CHRISTMAS_GIFT} picks randomly from all 10 {@link #GIFT_VARIANTS} on placement (like paintings).
 */
public enum CustomItem {

    CHRISTMAS_TREE(
            "christmas_tree", "christmas_tree",
            "<#2E7D32>Christmas Tree</#2E7D32>",
            List.of(
                    "<gray>A lush decorated spruce with ornaments,</gray>",
                    "<gray>glowing fairy lights, and a golden star.</gray>",
                    "<dark_gray>Right-click placed tree to play Christmas tunes</dark_gray>"
            ),
            Material.SPRUCE_SAPLING, Placement.FLOOR, 1.35f, 1.15f, 2.4f, 12, false, false
    ),

    CHRISTMAS_GIFT(
            "christmas_gift", "gift_red",
            "<#E53935>Christmas Gift</#E53935> <gold>(Random Style)</gold>",
            List.of(
                    "<gray>Places a random festive gift from</gray>",
                    "<gray>10 unique shapes & patterns (like paintings!).</gray>",
                    "<gray>Right-click a placed gift with an item</gray>",
                    "<gray>to wrap a surprise inside.</gray>"
            ),
            Material.RED_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.75f, 0.85f, 0, true, true
    ),

    HOLIDAY_WREATH(
            "holiday_wreath", "holiday_wreath",
            "<#388E3C>Holiday Wreath</#388E3C>",
            List.of(
                    "<gray>An evergreen wreath with holly berries,</gray>",
                    "<gray>gold bells, and a velvet red bow.</gray>",
                    "<dark_gray>Hang on any wall or door</dark_gray>"
            ),
            Material.SPRUCE_LEAVES, Placement.WALL, 1.05f, 0.9f, 0.9f, 5, false, false
    ),

    STRING_LIGHTS(
            "string_lights", "string_lights",
            "<#FFB300>Festive String Lights</#FFB300>",
            List.of(
                    "<gray>Tileable vintage holiday lights draped</gray>",
                    "<gray>along a dark evergreen cord.</gray>",
                    "<dark_gray>Hang along walls, roofs, or eaves</dark_gray>"
            ),
            Material.GLOWSTONE_DUST, Placement.WALL, 1.0f, 1.0f, 0.7f, 14, false, false
    ),

    FESTIVE_SNOWMAN(
            "festive_snowman", "festive_snowman",
            "<#81D4FA>Festive Snowman</#81D4FA>",
            List.of(
                    "<gray>A cheerful top-hatted snowman with a</gray>",
                    "<gray>carrot nose and cozy plaid scarf.</gray>",
                    "<dark_gray>Place outdoors or by the hearth</dark_gray>"
            ),
            Material.SNOWBALL, Placement.FLOOR, 1.15f, 0.85f, 1.85f, 0, false, false
    ),

    WREATH_DOOR(
            "wreath_door", "wreath_door",
            "<#A1622E>Festive Wreath Door</#A1622E>",
            List.of(
                    "<gray>A carved holiday cabin door hung with</gray>",
                    "<gray>a lit evergreen wreath and red bow.</gray>",
                    "<dark_gray>Right-click to open or close</dark_gray>"
            ),
            Material.SPRUCE_DOOR, Placement.DOOR, 1.0f, 1.0f, 2.0f, 4, false, false
    ),

    // ---- 10 Concrete Gift Variants (used directly or rolled randomly by CHRISTMAS_GIFT) ----

    GIFT_RED(
            "gift_red", "gift_red",
            "<#D32F2F>Crimson & Gold Gift</#D32F2F>",
            giftLore("Classic crimson damask present tied with a satin gold bow."),
            Material.RED_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.75f, 0.85f, 0, true, false
    ),

    GIFT_GREEN(
            "gift_green", "gift_green",
            "<#1B8A5A>Emerald Striped Gift</#1B8A5A>",
            giftLore("Tall candy-striped present topped with a holly bow."),
            Material.GREEN_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.65f, 1.05f, 0, true, false
    ),

    GIFT_BLUE(
            "gift_blue", "gift_blue",
            "<#42A5F5>Frosty Snowflake Gift</#42A5F5>",
            giftLore("Wide royal-blue sweater box with a shimmering silver rosette."),
            Material.BLUE_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.85f, 0.62f, 0, true, false
    ),

    GIFT_GOLD(
            "gift_gold", "gift_gold",
            "<#FFD54F>Gilded Velvet Gift</#FFD54F>",
            giftLore("Embossed champagne-gold cube with burgundy ribbon & bells."),
            Material.YELLOW_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.72f, 0.85f, 0, true, false
    ),

    GIFT_PLAID(
            "gift_plaid", "gift_plaid",
            "<#C62828>Cabin Tartan Gift</#C62828>",
            giftLore("Cozy tartan plaid box tied with twine and a pine sprig."),
            Material.BROWN_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.78f, 0.74f, 0, true, false
    ),

    GIFT_PEPPERMINT(
            "gift_peppermint", "gift_peppermint",
            "<#FF7043>Peppermint Hatbox Gift</#FF7043>",
            giftLore("Round candy-striped hatbox with a mini candy cane topper."),
            Material.PINK_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.72f, 0.85f, 0, true, false
    ),

    GIFT_PURPLE(
            "gift_purple", "gift_purple",
            "<#AB47BC>Sugarplum Star Gift</#AB47BC>",
            giftLore("Slender velvet plum box with rose-gold ribbon and star tag."),
            Material.PURPLE_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.62f, 1.05f, 0, true, false
    ),

    GIFT_KRAFT(
            "gift_kraft", "gift_kraft",
            "<#BCAAA4>Nordic Kraft Parcel</#BCAAA4>",
            giftLore("Wide stitched brown-kraft parcel tied with evergreen & twine."),
            Material.LIGHT_GRAY_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.85f, 0.68f, 0, true, false
    ),

    GIFT_STACK(
            "gift_stack", "gift_stack",
            "<#5C6BC0>Double-Stacked Gifts</#5C6BC0>",
            giftLore("Two playfully stacked presents in navy, silver, red & gold."),
            Material.CYAN_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.8f, 1.0f, 0, true, false
    ),

    GIFT_TRIO(
            "gift_trio", "gift_trio",
            "<#66BB6A>Mini Gift Trio</#66BB6A>",
            giftLore("A cozy cluster of three petite holiday presents."),
            Material.LIME_SHULKER_BOX, Placement.FLOOR, 1.0f, 0.9f, 0.65f, 0, true, false
    );

    public enum Placement {
        FLOOR,
        WALL,
        DOOR
    }

    public static final String NAMESPACE = "blimpcustoms";

    /** All 10 concrete gift variants rolled randomly when placing {@link #CHRISTMAS_GIFT}. */
    public static final List<CustomItem> GIFT_VARIANTS = Arrays.stream(values())
            .filter(item -> item.wrappableGift && !item.randomGift)
            .toList();

    /** Core non-variant catalog items (shown in the top row of /christmas). */
    public static final List<CustomItem> PRIMARY_ITEMS = Arrays.stream(values())
            .filter(item -> !item.wrappableGift || item.randomGift)
            .toList();

    private final String id;
    private final String modelId;
    private final String displayName;
    private final List<String> lore;
    private final Material baseMaterial;
    private final Placement placement;
    private final float displayScale;
    private final float hitboxWidth;
    private final float hitboxHeight;
    private final int lightLevel;
    private final boolean wrappableGift;
    private final boolean randomGift;

    CustomItem(
            String id,
            String modelId,
            String displayName,
            List<String> lore,
            Material baseMaterial,
            Placement placement,
            float displayScale,
            float hitboxWidth,
            float hitboxHeight,
            int lightLevel,
            boolean wrappableGift,
            boolean randomGift
    ) {
        this.id = id;
        this.modelId = modelId;
        this.displayName = displayName;
        this.lore = lore;
        this.baseMaterial = baseMaterial;
        this.placement = placement;
        this.displayScale = displayScale;
        this.hitboxWidth = hitboxWidth;
        this.hitboxHeight = hitboxHeight;
        this.lightLevel = lightLevel;
        this.wrappableGift = wrappableGift;
        this.randomGift = randomGift;
    }

    private static List<String> giftLore(String blurb) {
        return List.of(
                "<gray>" + blurb + "</gray>",
                "<dark_gray>Right-click placed gift to wrap an item</dark_gray>"
        );
    }

    public String id() {
        return id;
    }

    public String modelId() {
        return modelId;
    }

    public String displayName() {
        return displayName;
    }

    public List<String> lore() {
        return lore;
    }

    public Material baseMaterial() {
        return baseMaterial;
    }

    public Placement placement() {
        return placement;
    }

    public float displayScale() {
        return displayScale;
    }

    public float hitboxWidth() {
        return hitboxWidth;
    }

    public float hitboxHeight() {
        return hitboxHeight;
    }

    public int lightLevel() {
        return lightLevel;
    }

    public boolean wrappableGift() {
        return wrappableGift;
    }

    public boolean isRandomGift() {
        return randomGift;
    }

    /** Resource pack item definition key: {@code blimpcustoms:<modelId>}. */
    public NamespacedKey modelKey() {
        return new NamespacedKey(NAMESPACE, modelId);
    }

    /** Picks a random concrete gift variant (like vanilla paintings). */
    public static CustomItem randomGift(RandomGenerator rng) {
        return GIFT_VARIANTS.get(rng.nextInt(GIFT_VARIANTS.size()));
    }

    public static Optional<CustomItem> byId(String raw) {
        if (raw == null || raw.isBlank()) return Optional.empty();
        String needle = raw.trim().toLowerCase(Locale.ROOT);
        return Arrays.stream(values()).filter(item -> item.id.equals(needle)).findFirst();
    }
}
