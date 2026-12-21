package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.block.Block;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.player.PlayerInteractEntityEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.world.ChunkLoadEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;

import java.util.Optional;

/**
 * Handles placing, wrapping/unwrapping, breaking, and resource-pack delivery for Christmas decorations.
 */
final class DecorListener implements Listener {

    private final BlimpCustomsPlugin plugin;
    private final DecorationManager decorations;

    DecorListener(BlimpCustomsPlugin plugin, DecorationManager decorations) {
        this.plugin = plugin;
        this.decorations = decorations;
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        if (plugin.sendPackOnJoin()) {
            plugin.sendResourcePack(event.getPlayer(), false);
        }
        if (plugin.recipesEnabled() && plugin.unlockRecipesOnJoin()) {
            plugin.recipes().unlockFor(event.getPlayer());
        }
    }

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onPlace(PlayerInteractEvent event) {
        if (event.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        if (event.getHand() != EquipmentSlot.HAND) return;

        ItemStack held = event.getItem();
        Optional<CustomItem> maybeItem = Items.identify(held);
        if (maybeItem.isEmpty()) return;

        // Always cancel vanilla block/item placement for our custom items.
        event.setCancelled(true);

        Player player = event.getPlayer();
        if (!player.hasPermission("blimpcustoms.use")) {
            player.sendMessage(Items.mm("<#E53935>You don't have permission to place Christmas decorations.</#E53935>"));
            return;
        }
        if (plugin.isWorldDisabled(player.getWorld().getName())) {
            player.sendMessage(Items.mm("<#E53935>Christmas decorations are disabled in this world.</#E53935>"));
            return;
        }

        Block clicked = event.getClickedBlock();
        if (clicked == null) return;

        CustomItem item = maybeItem.get();
        var placed = decorations.place(item, clicked, event.getBlockFace(), player.getLocation().getYaw());
        if (placed.isEmpty()) {
            String hint = switch (item.placement()) {
                case FLOOR -> "Place this decoration on top of a solid block.";
                case WALL -> "Hang this decoration on the side of a wall block.";
                case DOOR -> "Place this door on top of a floor block with 2 blocks of vertical space.";
            };
            player.sendMessage(Items.mm("<#FFB300>" + hint + "</#FFB300>"));
            return;
        }

        if (player.getGameMode() != GameMode.CREATIVE && held != null) {
            held.setAmount(held.getAmount() - 1);
        }
    }

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onInteractDecoration(PlayerInteractEntityEvent event) {
        if (event.getHand() != EquipmentSlot.HAND) return;
        if (!(event.getRightClicked() instanceof Interaction hitbox)) return;
        if (!decorations.isDecoration(hitbox)) return;

        event.setCancelled(true);
        Player player = event.getPlayer();
        if (!player.hasPermission("blimpcustoms.use")) return;

        Optional<CustomItem> maybeItem = decorations.itemOf(hitbox);
        if (maybeItem.isEmpty()) return;
        CustomItem item = maybeItem.get();

        // Sneak + right-click picks up any decoration cleanly.
        if (player.isSneaking()) {
            boolean drop = player.getGameMode() != GameMode.CREATIVE;
            decorations.remove(hitbox, drop);
            return;
        }

        // Door interaction: right-click toggles open/closed.
        if (item.placement() == CustomItem.Placement.DOOR) {
            decorations.toggleDoor(hitbox);
            return;
        }

        // Christmas Tree music box: right-click toggles 10-song shuffled Christmas radio on/off.
        if (item == CustomItem.CHRISTMAS_TREE && plugin.treeMusicEnabled()) {
            TreeMusic.Tune nowPlaying = plugin.treeMusic().toggleShuffle(hitbox);
            if (nowPlaying != null) {
                player.sendActionBar(Items.mm("<#FFD54F>♪</#FFD54F> <gray>Shuffle on:</gray> <#66BB6A>" + nowPlaying.title() + "</#66BB6A> <dark_gray>(click to stop)</dark_gray>"));
            } else {
                player.sendActionBar(Items.mm("<gray>♪ Tree music stopped</gray>"));
            }
            return;
        }

        // Wrapped gift interaction: empty hand unwraps, holding an item wraps it inside.
        if (item.wrappableGift() && plugin.wrappableGifts()) {
            ItemStack hand = player.getInventory().getItemInMainHand();
            Optional<ItemStack> unwrapped = decorations.unwrapGift(hitbox);
            if (unwrapped.isPresent()) {
                ItemStack reward = unwrapped.get();
                player.getInventory().addItem(reward).values()
                        .forEach(leftover -> player.getWorld().dropItemNaturally(player.getLocation(), leftover));
                player.sendMessage(Items.mm("<#FFD54F>✦ You unwrapped a surprise gift!</#FFD54F>"));
                return;
            }
            if (!hand.getType().isAir() && Items.identify(hand).isEmpty()) {
                ItemStack single = hand.clone();
                single.setAmount(1);
                if (decorations.wrapGift(hitbox, single)) {
                    if (player.getGameMode() != GameMode.CREATIVE) {
                        hand.setAmount(hand.getAmount() - 1);
                    }
                    player.sendMessage(Items.mm("<#2E7D32>✦ Wrapped your item inside the gift!</#2E7D32> <gray>Right-click to unwrap.</gray>"));
                }
            } else {
                player.sendMessage(Items.mm("<gray>Hold any item and right-click to wrap it inside, or sneak + right-click to pick up.</gray>"));
            }
        }
    }

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onBreakDecoration(EntityDamageByEntityEvent event) {
        if (!(event.getEntity() instanceof Interaction hitbox)) return;
        if (!decorations.isDecoration(hitbox)) return;

        event.setCancelled(true);
        if (!(event.getDamager() instanceof Player player)) return;
        if (!player.hasPermission("blimpcustoms.use")) return;

        boolean drop = player.getGameMode() != GameMode.CREATIVE;
        decorations.remove(hitbox, drop);
    }

    @EventHandler
    public void onChunkLoad(ChunkLoadEvent event) {
        decorations.syncChunkLights(event.getChunk());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBlockBreak(BlockBreakEvent event) {
        Block broken = event.getBlock();
        Bukkit.getScheduler().runTask(plugin, () -> decorations.restoreLightAt(broken));
    }
}
