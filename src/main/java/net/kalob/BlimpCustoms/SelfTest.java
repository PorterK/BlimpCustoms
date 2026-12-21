package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.Chunk;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.type.Light;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/**
 * Headless self-test invoked in CI on a live Paper 26.4.1 server via {@code -Dblimpcustoms.selftest=true}.
 */
final class SelfTest {

    static final String PROPERTY = "blimpcustoms.selftest";

    private final BlimpCustomsPlugin plugin;
    private final List<String> failures = new ArrayList<>();
    private final List<String> notes = new ArrayList<>();
    private Location origin;

    SelfTest(BlimpCustomsPlugin plugin) {
        this.plugin = plugin;
    }

    void start() {
        Bukkit.getScheduler().runTaskLater(plugin, this::run, 40L);
    }

    private void run() {
        step("prepare test area", this::prepare);
        step("item models & PDC tags", this::checkItemStacks);
        step("place & remove floor decorations", this::checkFloorPlacement);
        step("place & remove wall decorations", this::checkWallPlacement);
        step("string lights snow, corners & light sync", this::checkStringLightEdgeCases);
        step("place, toggle & remove wreath door", this::checkDoorPlacement);
        step("wrap & unwrap gift box", this::checkGiftWrapping);
        step("random painting-style gift placement", this::checkRandomGiftPlacement);
        step("survival crafting recipes registered", this::checkRecipes);
        checkRealLightPropagationThenFinish();
    }

    private void prepare() {
        World world = Bukkit.getWorlds().getFirst();
        origin = world.getSpawnLocation().getBlock().getLocation().add(8, 2, 8);
        Chunk chunk = origin.getChunk();
        world.setChunkForceLoaded(chunk.getX(), chunk.getZ(), true);
        origin.getBlock().setType(Material.OAK_PLANKS, false);
        origin.clone().add(0, 1, 0).getBlock().setType(Material.AIR, false);
        origin.clone().add(0, 2, 0).getBlock().setType(Material.AIR, false);
        origin.clone().add(2, 1, 0).getBlock().setType(Material.OAK_PLANKS, false);
        origin.clone().add(2, 1, -1).getBlock().setType(Material.AIR, false);
    }

    private void checkItemStacks() {
        for (CustomItem item : CustomItem.values()) {
            ItemStack stack = Items.create(item);
            ItemMeta meta = stack.getItemMeta();
            expect(meta != null, item.id() + " missing ItemMeta");
            if (meta != null) {
                expect(item.modelKey().equals(meta.getItemModel()),
                        item.id() + " wrong itemModel: " + meta.getItemModel());
            }
            expect(Items.identify(stack).orElse(null) == item,
                    item.id() + " failed PDC identification");
            expect(item.baseMaterial().getMaxStackSize() == 64,
                    item.id() + " base material does not stack to 64: " + item.baseMaterial());
        }
    }

    private void checkFloorPlacement() {
        Block floor = origin.getBlock();
        var placed = plugin.decorations().place(CustomItem.CHRISTMAS_TREE, floor, BlockFace.UP, 45f);
        expect(placed.isPresent(), "failed to place christmas_tree");
        if (placed.isPresent()) {
            var decor = placed.get();
            expect(decor.display().isValid(), "tree ItemDisplay invalid");
            expect(decor.hitbox().isValid(), "tree Interaction invalid");
            expect(floor.getRelative(BlockFace.UP).getType() == Material.LIGHT, "tree did not emit LIGHT block");

            TreeMusic.Tune started = plugin.treeMusic().toggleShuffle(decor.hitbox());
            expect(started != null && plugin.treeMusic().isPlaying(decor.hitbox().getUniqueId()),
                    "tree shuffle music did not start on toggleShuffle");
            expect(plugin.treeMusic().toggleShuffle(decor.hitbox()) == null
                    && !plugin.treeMusic().isPlaying(decor.hitbox().getUniqueId()),
                    "tree shuffle music did not stop on second toggleShuffle");
            plugin.treeMusic().toggleShuffle(decor.hitbox());

            plugin.decorations().remove(decor.hitbox(), false);
            expect(!plugin.treeMusic().isPlaying(decor.hitbox().getUniqueId()), "tree music still active after remove");
            expect(!decor.display().isValid(), "tree ItemDisplay still alive after remove");
            expect(floor.getRelative(BlockFace.UP).getType() == Material.AIR, "tree LIGHT block not cleaned up");
        }
    }

    private void checkWallPlacement() {
        Block wall = origin.clone().add(2, 1, 0).getBlock();
        var placed = plugin.decorations().place(CustomItem.STRING_LIGHTS, wall, BlockFace.NORTH, 0f);
        expect(placed.isPresent(), "failed to place string_lights on north wall");
        if (placed.isPresent()) {
            var decor = placed.get();
            Block lightBlock = wall.getRelative(BlockFace.NORTH);
            expect(lightBlock.getType() == Material.LIGHT, "string_lights did not emit LIGHT block");
            expect(lightBlock.getBlockData() instanceof Light ld && ld.getLevel() == CustomItem.STRING_LIGHTS.lightLevel(),
                    "string_lights LIGHT block did not have expected level " + CustomItem.STRING_LIGHTS.lightLevel());
            plugin.decorations().remove(decor.hitbox(), false);
            expect(lightBlock.getType() == Material.AIR, "string_lights LIGHT block not cleaned up");
        }
    }

    private void checkStringLightEdgeCases() {
        // 1. Replaceable snow layer in target space must still get a LIGHT block
        Block snowWall = origin.clone().add(4, 1, 0).getBlock();
        snowWall.setType(Material.OAK_PLANKS, false);
        Block snowFloor = origin.clone().add(4, 0, -1).getBlock();
        snowFloor.setType(Material.OAK_PLANKS, false);
        Block snowTarget = snowWall.getRelative(BlockFace.NORTH);
        snowTarget.setType(Material.SNOW, false);

        var onSnow = plugin.decorations().place(CustomItem.STRING_LIGHTS, snowWall, BlockFace.NORTH, 0f);
        expect(onSnow.isPresent(), "failed to place string_lights into replaceable snow space");
        if (onSnow.isPresent()) {
            expect(snowTarget.getType() == Material.LIGHT, "string_lights placed in snow did not emit LIGHT block");
            // Simulate LIGHT block getting cleared, then verify syncDecorationLight restores it
            snowTarget.setType(Material.AIR, true);
            plugin.decorations().syncDecorationLight(onSnow.get().hitbox());
            expect(snowTarget.getType() == Material.LIGHT, "syncDecorationLight did not restore missing LIGHT block");
            plugin.decorations().remove(onSnow.get().hitbox(), false);
            expect(snowTarget.getType() == Material.AIR, "snow-placed string_lights LIGHT block not cleaned up");
        }

        // 2. Inside corner: wreath (level 5) + string_lights (level 15) sharing one target block
        Block northWall = origin.clone().add(6, 1, 1).getBlock();
        Block eastWall = origin.clone().add(5, 1, 0).getBlock();
        Block corner = origin.clone().add(6, 1, 0).getBlock();
        northWall.setType(Material.OAK_PLANKS, false);
        eastWall.setType(Material.OAK_PLANKS, false);
        corner.setType(Material.AIR, false);

        var wreath = plugin.decorations().place(CustomItem.HOLIDAY_WREATH, northWall, BlockFace.NORTH, 0f);
        var lights = plugin.decorations().place(CustomItem.STRING_LIGHTS, eastWall, BlockFace.EAST, 90f);
        expect(wreath.isPresent() && lights.isPresent(), "failed to place inside-corner wreath + string_lights");
        if (wreath.isPresent() && lights.isPresent()) {
            expect(corner.getBlockData() instanceof Light ld && ld.getLevel() == CustomItem.STRING_LIGHTS.lightLevel(),
                    "inside-corner LIGHT did not upgrade to string_lights level");
            plugin.decorations().remove(lights.get().hitbox(), false);
            expect(corner.getBlockData() instanceof Light ld && ld.getLevel() == CustomItem.HOLIDAY_WREATH.lightLevel(),
                    "inside-corner LIGHT did not downgrade cleanly to wreath level after removing string_lights");
            plugin.decorations().remove(wreath.get().hitbox(), false);
            expect(corner.getType() == Material.AIR, "inside-corner LIGHT not cleaned up after removing last decoration");
        }
    }

    private void checkRealLightPropagationThenFinish() {
        Block wall = origin.clone().add(2, 1, 0).getBlock();
        Block target = wall.getRelative(BlockFace.NORTH);
        Block adjacent = target.getRelative(BlockFace.NORTH);
        target.setType(Material.AIR, true);
        adjacent.setType(Material.AIR, true);

        var placed = plugin.decorations().place(CustomItem.STRING_LIGHTS, wall, BlockFace.NORTH, 0f);
        if (placed.isEmpty()) {
            failures.add("real light propagation: failed to place string_lights");
            finish();
            return;
        }
        var decor = placed.get();
        // Wait 5 ticks for Paper's Starlight engine to propagate block light into neighboring blocks
        Bukkit.getScheduler().runTaskLater(plugin, () -> {
            step("string lights propagate real block light", () -> {
                int selfLight = target.getLightFromBlocks();
                int adjLight = adjacent.getLightFromBlocks();
                expect(selfLight == CustomItem.STRING_LIGHTS.lightLevel(),
                        "expected string_lights block light " + CustomItem.STRING_LIGHTS.lightLevel() + ", got " + selfLight);
                expect(adjLight == CustomItem.STRING_LIGHTS.lightLevel() - 1,
                        "expected adjacent block light " + (CustomItem.STRING_LIGHTS.lightLevel() - 1) + ", got " + adjLight);
                plugin.decorations().remove(decor.hitbox(), false);
                expect(target.getType() == Material.AIR, "propagation test LIGHT block not cleaned up");
            });
            finish();
        }, 5L);
    }

    private void checkDoorPlacement() {
        Block floor = origin.getBlock();
        Block bottom = floor.getRelative(BlockFace.UP);
        Block top = bottom.getRelative(BlockFace.UP);
        var placed = plugin.decorations().place(CustomItem.WREATH_DOOR, floor, BlockFace.UP, 0f);
        expect(placed.isPresent(), "failed to place wreath_door");
        if (placed.isPresent()) {
            var decor = placed.get();
            expect(bottom.getType() == Material.BARRIER && top.getType() == Material.BARRIER,
                    "closed wreath_door did not place 1x2 BARRIER blocks");
            boolean opened = plugin.decorations().toggleDoor(decor.hitbox());
            expect(opened, "toggleDoor did not open wreath_door");
            expect(bottom.getType() == Material.AIR, "opened wreath_door did not clear bottom barrier");
            boolean closed = !plugin.decorations().toggleDoor(decor.hitbox());
            expect(closed, "toggleDoor did not close wreath_door");
            expect(bottom.getType() == Material.BARRIER, "re-closed wreath_door did not restore barrier");
            plugin.decorations().remove(decor.hitbox(), false);
            expect(bottom.getType() == Material.AIR && top.getType() == Material.AIR,
                    "wreath_door blocks not cleaned up on remove");
        }
    }

    private void checkGiftWrapping() {
        Block floor = origin.getBlock();
        var placed = plugin.decorations().place(CustomItem.GIFT_RED, floor, BlockFace.UP, 0f);
        expect(placed.isPresent(), "failed to place gift_red");
        if (placed.isPresent()) {
            var hitbox = placed.get().hitbox();
            expect(plugin.decorations().wrapGift(hitbox, new ItemStack(Material.DIAMOND, 1)), "failed to wrap diamond");
            Optional<ItemStack> unwrapped = plugin.decorations().unwrapGift(hitbox);
            expect(unwrapped.isPresent() && unwrapped.get().getType() == Material.DIAMOND, "unwrapped item mismatch");
            plugin.decorations().remove(hitbox, false);
        }
    }

    private void checkRandomGiftPlacement() {
        Block floor = origin.getBlock();
        var placed = plugin.decorations().place(CustomItem.CHRISTMAS_GIFT, floor, BlockFace.UP, 0f);
        expect(placed.isPresent(), "failed to place random christmas_gift");
        if (placed.isPresent()) {
            var hitbox = placed.get().hitbox();
            Optional<CustomItem> resolved = plugin.decorations().itemOf(hitbox);
            expect(resolved.isPresent() && CustomItem.GIFT_VARIANTS.contains(resolved.get()),
                    "random christmas_gift did not resolve to a concrete gift variant: " + resolved);
            plugin.decorations().remove(hitbox, false);
        }
    }

    private void checkRecipes() {
        expect(plugin.recipes().keys().size() == 6,
                "expected 6 registered crafting recipes, got " + plugin.recipes().keys().size());
        for (var key : plugin.recipes().keys()) {
            expect(Bukkit.getRecipe(key) != null, "recipe missing from server registry: " + key);
        }
    }

    private void step(String name, Runnable check) {
        try {
            check.run();
            notes.add("ok: " + name);
        } catch (Exception | LinkageError e) {
            failures.add(name + " threw " + e);
        }
    }

    private void expect(boolean condition, String message) {
        if (!condition) failures.add(message);
    }

    private void finish() {
        List<String> lines = new ArrayList<>();
        lines.add(failures.isEmpty() ? "PASS" : "FAIL");
        failures.forEach(f -> lines.add("FAIL: " + f));
        lines.addAll(notes);
        try {
            Path out = plugin.getDataFolder().toPath().resolve("selftest-result.txt");
            Files.createDirectories(out.getParent());
            Files.write(out, lines, StandardCharsets.UTF_8);
        } catch (IOException e) {
            plugin.getLogger().severe("Could not write self-test result: " + e);
        }
        lines.forEach(plugin.getLogger()::info);
        Bukkit.shutdown();
    }
}
