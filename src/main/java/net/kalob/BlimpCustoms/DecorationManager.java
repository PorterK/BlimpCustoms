package net.kalob.BlimpCustoms;

import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.type.Light;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataContainer;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.util.Transformation;
import org.joml.AxisAngle4f;
import org.joml.Vector3f;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Spawns, tracks, illuminates, and removes placed Christmas decorations using
 * paired {@link ItemDisplay} and {@link Interaction} entities tagged via PDC.
 */
public final class DecorationManager {

    static final NamespacedKey DECOR_UUID_KEY = new NamespacedKey(CustomItem.NAMESPACE, "decor_uuid");
    static final NamespacedKey DECOR_ITEM_KEY = new NamespacedKey(CustomItem.NAMESPACE, "decor_item");
    static final NamespacedKey DROP_ITEM_KEY = new NamespacedKey(CustomItem.NAMESPACE, "drop_item");
    static final NamespacedKey DISPLAY_UUID_KEY = new NamespacedKey(CustomItem.NAMESPACE, "display_uuid");
    static final NamespacedKey LIGHT_POS_KEY = new NamespacedKey(CustomItem.NAMESPACE, "light_pos");
    static final NamespacedKey WRAPPED_ITEM_KEY = new NamespacedKey(CustomItem.NAMESPACE, "wrapped_item");
    static final NamespacedKey DOOR_BASE_POS_KEY = new NamespacedKey(CustomItem.NAMESPACE, "door_base_pos");
    static final NamespacedKey DOOR_OPEN_KEY = new NamespacedKey(CustomItem.NAMESPACE, "door_open");

    private final BlimpCustomsPlugin plugin;

    public DecorationManager(BlimpCustomsPlugin plugin) {
        this.plugin = plugin;
    }

    public record PlacedDecoration(ItemDisplay display, Interaction hitbox) {}

    /**
     * Places a custom Christmas decoration at the target block & face.
     * Floor items snap to 45-degree increments facing the player; wall items hug the clicked face.
     */
    public Optional<PlacedDecoration> place(CustomItem placedItem, Block clickedBlock, BlockFace face, float playerYaw) {
        // Painting-style random gift: resolve a random concrete gift variant on placement,
        // while remembering CHRISTMAS_GIFT as the stackable drop item when broken.
        CustomItem item = placedItem.isRandomGift()
                ? CustomItem.randomGift(ThreadLocalRandom.current())
                : placedItem;
        CustomItem dropItem = placedItem;

        if ((item.placement() == CustomItem.Placement.FLOOR || item.placement() == CustomItem.Placement.DOOR)
                && face != BlockFace.UP) {
            return Optional.empty();
        }
        if (item.placement() == CustomItem.Placement.WALL && !isHorizontal(face)) {
            return Optional.empty();
        }

        Block target = clickedBlock.getRelative(face);
        if (!isOpenSpace(target)) {
            return Optional.empty();
        }
        Block upper = target.getRelative(BlockFace.UP);
        if (item.placement() == CustomItem.Placement.DOOR && !isOpenSpace(upper)) {
            return Optional.empty();
        }

        World world = target.getWorld();
        UUID decorId = UUID.randomUUID();
        float yaw = switch (item.placement()) {
            case FLOOR -> snapYaw45(playerYaw + 180f);
            case DOOR -> snapYaw90(playerYaw + 180f);
            case WALL -> wallFaceToYaw(face);
        };

        Location baseLoc = new Location(world, target.getX() + 0.5, target.getY(), target.getZ() + 0.5, yaw, 0f);
        Location displayLoc = baseLoc.clone();
        if (item.placement() == CustomItem.Placement.FLOOR || item.placement() == CustomItem.Placement.DOOR) {
            // ItemDisplay FIXED origin is model center (8, 8, 8) -> lift by 0.5 * scale so model y=0 sits flush on the floor.
            displayLoc.add(0.0, 0.5 * item.displayScale(), 0.0);
        } else {
            // Center on the block height and nudge toward the supporting wall face.
            displayLoc.add(0.0, 0.5, 0.0);
        }

        ItemDisplay display = world.spawn(displayLoc, ItemDisplay.class, entity -> {
            entity.setItemStack(Items.create(item));
            entity.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.FIXED);
            entity.setBillboard(Display.Billboard.FIXED);
            entity.setPersistent(true);
            float s = item.displayScale();
            entity.setTransformation(new Transformation(
                    new Vector3f(0f, 0f, 0f),
                    new AxisAngle4f(0f, 0f, 1f, 0f),
                    new Vector3f(s, s, s),
                    new AxisAngle4f(0f, 0f, 1f, 0f)
            ));
            if (item.lightLevel() > 0) {
                entity.setBrightness(new Display.Brightness(Math.min(15, item.lightLevel() + 2), 15));
            }
            PersistentDataContainer pdc = entity.getPersistentDataContainer();
            pdc.set(DECOR_UUID_KEY, PersistentDataType.STRING, decorId.toString());
            pdc.set(DECOR_ITEM_KEY, PersistentDataType.STRING, item.id());
        });

        String lightPos = null;
        String doorBasePos = null;
        if (item.placement() == CustomItem.Placement.DOOR) {
            target.setType(Material.BARRIER, false);
            upper.setType(Material.BARRIER, false);
            doorBasePos = encodePos(target);
        } else if (plugin.emitLight() && item.lightLevel() > 0 && target.getType().isAir()) {
            setLightBlock(target, item.lightLevel());
            lightPos = encodePos(target);
        }

        final String finalLightPos = lightPos;
        final String finalDoorBasePos = doorBasePos;
        Location hitboxLoc = item.placement() == CustomItem.Placement.WALL
                ? new Location(world, target.getX() + 0.5, target.getY() + 0.1, target.getZ() + 0.5)
                : baseLoc.clone();

        Interaction hitbox = world.spawn(hitboxLoc, Interaction.class, entity -> {
            entity.setInteractionWidth(item.hitboxWidth());
            entity.setInteractionHeight(item.hitboxHeight());
            entity.setResponsive(true);
            entity.setPersistent(true);
            PersistentDataContainer pdc = entity.getPersistentDataContainer();
            pdc.set(DECOR_UUID_KEY, PersistentDataType.STRING, decorId.toString());
            pdc.set(DECOR_ITEM_KEY, PersistentDataType.STRING, item.id());
            pdc.set(DROP_ITEM_KEY, PersistentDataType.STRING, dropItem.id());
            pdc.set(DISPLAY_UUID_KEY, PersistentDataType.STRING, display.getUniqueId().toString());
            if (finalLightPos != null) {
                pdc.set(LIGHT_POS_KEY, PersistentDataType.STRING, finalLightPos);
            }
            if (finalDoorBasePos != null) {
                pdc.set(DOOR_BASE_POS_KEY, PersistentDataType.STRING, finalDoorBasePos);
                pdc.set(DOOR_OPEN_KEY, PersistentDataType.BYTE, (byte) 0);
            }
        });

        if (plugin.particles()) {
            world.spawnParticle(Particle.SNOWFLAKE, displayLoc, 10, 0.25, 0.25, 0.25, 0.02);
        }
        world.playSound(displayLoc, Sound.BLOCK_WOOD_PLACE, 0.8f, 1.25f);
        return Optional.of(new PlacedDecoration(display, hitbox));
    }

    public boolean isDecoration(Entity entity) {
        if (!(entity instanceof Interaction)) return false;
        return entity.getPersistentDataContainer().has(DECOR_ITEM_KEY, PersistentDataType.STRING);
    }

    public Optional<CustomItem> itemOf(Entity entity) {
        String id = entity.getPersistentDataContainer().get(DECOR_ITEM_KEY, PersistentDataType.STRING);
        return CustomItem.byId(id);
    }

    /** Stores an item inside a placed gift box (returns false if one is already wrapped). */
    public boolean wrapGift(Interaction hitbox, ItemStack giftContent) {
        PersistentDataContainer pdc = hitbox.getPersistentDataContainer();
        if (pdc.has(WRAPPED_ITEM_KEY, PersistentDataType.BYTE_ARRAY)) {
            return false;
        }
        ItemStack copy = giftContent.clone();
        pdc.set(WRAPPED_ITEM_KEY, PersistentDataType.BYTE_ARRAY, copy.serializeAsBytes());
        if (plugin.particles()) {
            hitbox.getWorld().spawnParticle(Particle.HAPPY_VILLAGER, hitbox.getLocation().add(0, 0.5, 0), 8, 0.25, 0.25, 0.25, 0.0);
        }
        hitbox.getWorld().playSound(hitbox.getLocation(), Sound.ITEM_BUNDLE_INSERT, 0.9f, 1.15f);
        return true;
    }

    /** Unwraps and removes any stored gift item inside a placed gift box. */
    public Optional<ItemStack> unwrapGift(Interaction hitbox) {
        PersistentDataContainer pdc = hitbox.getPersistentDataContainer();
        byte[] raw = pdc.get(WRAPPED_ITEM_KEY, PersistentDataType.BYTE_ARRAY);
        if (raw == null || raw.length == 0) {
            return Optional.empty();
        }
        pdc.remove(WRAPPED_ITEM_KEY);
        ItemStack stack = ItemStack.deserializeBytes(raw);
        if (plugin.particles()) {
            hitbox.getWorld().spawnParticle(Particle.END_ROD, hitbox.getLocation().add(0, 0.5, 0), 14, 0.25, 0.3, 0.25, 0.04);
        }
        hitbox.getWorld().playSound(hitbox.getLocation(), Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.9f, 1.35f);
        return Optional.of(stack);
    }

    /** Swings a placed wreath door open or closed smoothly around its hinge edge. */
    public boolean toggleDoor(Interaction hitbox) {
        Optional<CustomItem> found = itemOf(hitbox);
        if (found.isEmpty() || found.get().placement() != CustomItem.Placement.DOOR) {
            return false;
        }
        CustomItem item = found.get();
        World world = hitbox.getWorld();
        PersistentDataContainer pdc = hitbox.getPersistentDataContainer();
        boolean opening = pdc.getOrDefault(DOOR_OPEN_KEY, PersistentDataType.BYTE, (byte) 0) == 0;
        pdc.set(DOOR_OPEN_KEY, PersistentDataType.BYTE, (byte) (opening ? 1 : 0));

        // Update 1x2 barrier collision blocks
        Block base = decodePos(world, pdc.get(DOOR_BASE_POS_KEY, PersistentDataType.STRING));
        if (base != null) {
            Block top = base.getRelative(BlockFace.UP);
            if (opening) {
                if (base.getType() == Material.BARRIER) base.setType(Material.AIR, false);
                if (top.getType() == Material.BARRIER) {
                    if (plugin.emitLight() && item.lightLevel() > 0) {
                        setLightBlock(top, item.lightLevel());
                    } else {
                        top.setType(Material.AIR, false);
                    }
                }
            } else {
                if (isOpenSpace(base)) base.setType(Material.BARRIER, false);
                if (isOpenSpace(top)) top.setType(Material.BARRIER, false);
            }
        }

        // Smoothly interpolate the ItemDisplay 90 degrees around the left hinge (x = -0.5, z = +0.40625)
        String displayIdRaw = pdc.get(DISPLAY_UUID_KEY, PersistentDataType.STRING);
        if (displayIdRaw != null) {
            try {
                if (world.getEntity(UUID.fromString(displayIdRaw)) instanceof ItemDisplay display) {
                    float s = item.displayScale();
                    display.setInterpolationDelay(0);
                    display.setInterpolationDuration(6);
                    if (opening) {
                        // Pivot around hinge (-0.5, 0, +0.40625) rotated -90 deg around Y
                        float hx = -0.5f * s;
                        float hz = 0.40625f * s;
                        display.setTransformation(new Transformation(
                                new Vector3f(hx + hz, 0f, hz - hx),
                                new AxisAngle4f((float) (-Math.PI / 2.0), 0f, 1f, 0f),
                                new Vector3f(s, s, s),
                                new AxisAngle4f(0f, 0f, 1f, 0f)
                        ));
                    } else {
                        display.setTransformation(new Transformation(
                                new Vector3f(0f, 0f, 0f),
                                new AxisAngle4f(0f, 0f, 1f, 0f),
                                new Vector3f(s, s, s),
                                new AxisAngle4f(0f, 0f, 1f, 0f)
                        ));
                    }
                }
            } catch (IllegalArgumentException ignored) {}
        }

        world.playSound(
                hitbox.getLocation(),
                opening ? Sound.BLOCK_WOODEN_DOOR_OPEN : Sound.BLOCK_WOODEN_DOOR_CLOSE,
                0.9f,
                1.05f
        );
        return opening;
    }

    /** Removes a placed decoration, clears its invisible light/barrier blocks, and returns any drops. */
    public Optional<CustomItem> remove(Interaction hitbox, boolean dropItems) {
        Optional<CustomItem> found = itemOf(hitbox);
        if (found.isEmpty()) return Optional.empty();

        if (plugin.treeMusic() != null) {
            plugin.treeMusic().stop(hitbox.getUniqueId());
        }

        World world = hitbox.getWorld();
        Location dropLoc = hitbox.getLocation().clone().add(0, 0.35, 0);
        PersistentDataContainer pdc = hitbox.getPersistentDataContainer();

        // Remove linked ItemDisplay
        String displayIdRaw = pdc.get(DISPLAY_UUID_KEY, PersistentDataType.STRING);
        if (displayIdRaw != null) {
            try {
                Entity display = world.getEntity(UUID.fromString(displayIdRaw));
                if (display != null) display.remove();
            } catch (IllegalArgumentException ignored) {}
        }

        // Clear any invisible light block we placed
        Block lightBlock = decodePos(world, pdc.get(LIGHT_POS_KEY, PersistentDataType.STRING));
        if (lightBlock != null && lightBlock.getType() == Material.LIGHT) {
            lightBlock.setType(Material.AIR, false);
        }

        // Clear any 1x2 barrier/light blocks for a placed door
        Block doorBase = decodePos(world, pdc.get(DOOR_BASE_POS_KEY, PersistentDataType.STRING));
        if (doorBase != null) {
            Block doorTop = doorBase.getRelative(BlockFace.UP);
            if (doorBase.getType() == Material.BARRIER || doorBase.getType() == Material.LIGHT) {
                doorBase.setType(Material.AIR, false);
            }
            if (doorTop.getType() == Material.BARRIER || doorTop.getType() == Material.LIGHT) {
                doorTop.setType(Material.AIR, false);
            }
        }

        // Drop any wrapped gift contents first
        unwrapGift(hitbox).ifPresent(wrapped -> world.dropItemNaturally(dropLoc, wrapped));

        if (dropItems) {
            String dropId = pdc.get(DROP_ITEM_KEY, PersistentDataType.STRING);
            CustomItem toDrop = CustomItem.byId(dropId).orElse(found.get());
            world.dropItemNaturally(dropLoc, Items.create(toDrop));
        }

        if (plugin.particles()) {
            world.spawnParticle(Particle.SNOWFLAKE, dropLoc, 12, 0.25, 0.25, 0.25, 0.03);
        }
        world.playSound(dropLoc, Sound.BLOCK_WOOD_BREAK, 0.8f, 1.1f);
        hitbox.remove();
        return found;
    }

    private static boolean isOpenSpace(Block block) {
        return block.getType().isAir() || block.getType() == Material.LIGHT || block.isReplaceable();
    }

    private static void setLightBlock(Block block, int level) {
        block.setType(Material.LIGHT, false);
        if (block.getBlockData() instanceof Light lightData) {
            lightData.setLevel(Math.max(1, Math.min(15, level)));
            block.setBlockData(lightData, false);
        }
    }

    private static String encodePos(Block block) {
        return block.getX() + "," + block.getY() + "," + block.getZ();
    }

    private static Block decodePos(World world, String encoded) {
        if (encoded == null || encoded.isBlank()) return null;
        String[] parts = encoded.split(",");
        if (parts.length != 3) return null;
        try {
            return world.getBlockAt(
                    Integer.parseInt(parts[0]),
                    Integer.parseInt(parts[1]),
                    Integer.parseInt(parts[2])
            );
        } catch (NumberFormatException e) {
            return null;
        }
    }

    static float snapYaw45(float yaw) {
        float normalized = ((yaw % 360f) + 360f) % 360f;
        float snapped = Math.round(normalized / 45f) * 45f;
        return snapped >= 360f ? 0f : snapped;
    }

    static float snapYaw90(float yaw) {
        float normalized = ((yaw % 360f) + 360f) % 360f;
        float snapped = Math.round(normalized / 90f) * 90f;
        return snapped >= 360f ? 0f : snapped;
    }

    static float wallFaceToYaw(BlockFace face) {
        return switch (face) {
            case NORTH -> 0f;
            case EAST -> 90f;
            case SOUTH -> 180f;
            case WEST -> 270f;
            default -> 0f;
        };
    }

    static boolean isHorizontal(BlockFace face) {
        return face == BlockFace.NORTH
                || face == BlockFace.SOUTH
                || face == BlockFace.EAST
                || face == BlockFace.WEST;
    }
}
