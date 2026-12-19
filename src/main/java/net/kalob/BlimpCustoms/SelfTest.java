package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.Chunk;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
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
        step("place, toggle & remove wreath door", this::checkDoorPlacement);
        step("wrap & unwrap gift box", this::checkGiftWrapping);
        step("random painting-style gift placement", this::checkRandomGiftPlacement);
        step("survival crafting recipes registered", this::checkRecipes);
        finish();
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
            expect(wall.getRelative(BlockFace.NORTH).getType() == Material.LIGHT, "string_lights did not emit LIGHT block");
            plugin.decorations().remove(decor.hitbox(), false);
            expect(wall.getRelative(BlockFace.NORTH).getType() == Material.AIR, "string_lights LIGHT block not cleaned up");
        }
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
