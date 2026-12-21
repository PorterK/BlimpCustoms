package net.kalob.BlimpCustoms;

import org.bukkit.block.BlockFace;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class CustomItemTest {

    @Test
    void allItemsHaveUniqueIdsAndLookupWorks() {
        Set<String> seen = new HashSet<>();
        for (CustomItem item : CustomItem.values()) {
            assertTrue(seen.add(item.id()), "duplicate id: " + item.id());
            assertEquals(item, CustomItem.byId(item.id()).orElseThrow());
            assertEquals(item, CustomItem.byId(item.id().toUpperCase()).orElseThrow());
            assertEquals(CustomItem.NAMESPACE, item.modelKey().getNamespace());
            assertEquals(item.modelId(), item.modelKey().getKey());
            assertFalse(item.baseMaterial().name().endsWith("_SHULKER_BOX"),
                    item.id() + " must use a stackable base material, not " + item.baseMaterial());
        }
        assertEquals(10, CustomItem.GIFT_VARIANTS.size(), "expected 10 random gift variants");
        assertTrue(CustomItem.CHRISTMAS_GIFT.isRandomGift());
        assertFalse(CustomItem.GIFT_VARIANTS.contains(CustomItem.CHRISTMAS_GIFT));
        assertTrue(CustomItem.GIFT_VARIANTS.contains(CustomItem.randomGift(new java.util.Random(42))));
        assertTrue(CustomItem.byId("nonexistent").isEmpty());
    }

    @Test
    void yawSnappingAndWallFacingWork() {
        assertEquals(0f, DecorationManager.snapYaw45(350f));
        assertEquals(45f, DecorationManager.snapYaw45(40f));
        assertEquals(90f, DecorationManager.snapYaw45(92f));
        assertEquals(270f, DecorationManager.snapYaw45(-90f));
        assertEquals(0f, DecorationManager.snapYaw90(340f));
        assertEquals(90f, DecorationManager.snapYaw90(70f));
        assertEquals(180f, DecorationManager.snapYaw90(170f));

        assertTrue(DecorationManager.isHorizontal(BlockFace.NORTH));
        assertTrue(DecorationManager.isHorizontal(BlockFace.EAST));
        assertFalse(DecorationManager.isHorizontal(BlockFace.UP));
        assertEquals(180f, DecorationManager.wallFaceToYaw(BlockFace.SOUTH));
    }

    @Test
    void sha1ParserValidates40HexChars() {
        byte[] parsed = BlimpCustomsPlugin.parseHexSha1("0123456789abcdef0123456789abcdef01234567");
        assertNotNull(parsed);
        assertEquals(20, parsed.length);
        assertEquals(0x01, parsed[0] & 0xFF);
        assertEquals(0x67, parsed[19] & 0xFF);

        assertNull(BlimpCustomsPlugin.parseHexSha1(""));
        assertNull(BlimpCustomsPlugin.parseHexSha1("not-a-hash"));
        assertNull(BlimpCustomsPlugin.parseHexSha1("zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz"));
    }

    @Test
    void everyItemHasCompleteResourcePackAssets() {
        Path packRoot = Path.of("resourcepack");
        assertTrue(Files.isRegularFile(packRoot.resolve("pack.mcmeta")), "pack.mcmeta missing");

        Path ns = packRoot.resolve("assets").resolve(CustomItem.NAMESPACE);
        for (CustomItem item : CustomItem.values()) {
            Path itemDef = ns.resolve("items").resolve(item.modelId() + ".json");
            Path model = ns.resolve("models/item").resolve(item.modelId() + ".json");
            Path texture = ns.resolve("textures/item").resolve(item.modelId() + ".png");

            assertTrue(Files.isRegularFile(itemDef), "missing item def: " + itemDef);
            assertTrue(Files.isRegularFile(model), "missing model json: " + model);
            assertTrue(Files.isRegularFile(texture), "missing texture png: " + texture);
        }

        // Translucent colored glow composite layer for Festive String Lights
        assertTrue(Files.isRegularFile(ns.resolve("models/item/string_lights_glow.json")), "missing string_lights_glow model");
        assertTrue(Files.isRegularFile(ns.resolve("textures/item/string_lights_glow.png")), "missing string_lights_glow texture");
        assertEquals(15, CustomItem.STRING_LIGHTS.lightLevel(), "string_lights should emit max light level 15");
    }
}
