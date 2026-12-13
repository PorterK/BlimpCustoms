package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;

import java.util.List;

/**
 * Festive inventory GUI where admins and builders can browse and grab custom Christmas items:
 * row 2 shows the 6 main decorations (including the painting-style random Christmas Gift),
 * and rows 3-4 show all 10 individual gift variants for direct placement.
 */
final class CatalogMenu implements Listener {

    private static final int SIZE = 45;
    private static final int[] PRIMARY_SLOTS = {10, 11, 12, 14, 15, 16};
    private static final int[] GIFT_SLOTS = {19, 20, 21, 22, 23, 24, 25, 29, 31, 33};
    private static final int PACK_SLOT = 40;

    private final BlimpCustomsPlugin plugin;

    CatalogMenu(BlimpCustomsPlugin plugin) {
        this.plugin = plugin;
    }

    void open(Player player) {
        Holder holder = new Holder();
        Inventory inv = Bukkit.createInventory(holder, SIZE, Items.mm("<#C62828><bold>BlimpCustoms</bold></#C62828> <dark_gray>Catalog</dark_gray>"));
        holder.inventory = inv;

        ItemStack redPane = Items.filler(Material.RED_STAINED_GLASS_PANE);
        ItemStack greenPane = Items.filler(Material.GREEN_STAINED_GLASS_PANE);
        ItemStack darkPane = Items.filler(Material.GRAY_STAINED_GLASS_PANE);
        for (int i = 0; i < SIZE; i++) {
            int row = i / 9;
            int col = i % 9;
            boolean border = row == 0 || row == 4 || col == 0 || col == 8;
            inv.setItem(i, border ? ((row + col) % 2 == 0 ? redPane : greenPane) : darkPane);
        }

        List<CustomItem> primary = CustomItem.PRIMARY_ITEMS;
        for (int i = 0; i < primary.size() && i < PRIMARY_SLOTS.length; i++) {
            inv.setItem(PRIMARY_SLOTS[i], Items.create(primary.get(i)));
        }

        List<CustomItem> gifts = CustomItem.GIFT_VARIANTS;
        for (int i = 0; i < gifts.size() && i < GIFT_SLOTS.length; i++) {
            inv.setItem(GIFT_SLOTS[i], Items.create(gifts.get(i)));
        }

        inv.setItem(PACK_SLOT, Items.icon(
                Material.NETHER_STAR,
                "<#FFD54F>Apply Resource Pack</#FFD54F>",
                "<gray>Click to re-send the custom 3D model</gray>",
                "<gray>resource pack to your client.</gray>"
        ));

        player.openInventory(inv);
    }

    @EventHandler
    public void onClick(InventoryClickEvent event) {
        if (!(event.getInventory().getHolder() instanceof Holder)) return;
        event.setCancelled(true);
        if (!(event.getWhoClicked() instanceof Player player)) return;

        int slot = event.getRawSlot();
        if (slot < 0 || slot >= SIZE) return;

        if (slot == PACK_SLOT) {
            player.closeInventory();
            plugin.sendResourcePack(player, true);
            return;
        }

        ItemStack clicked = event.getCurrentItem();
        Items.identify(clicked).ifPresent(item -> {
            int amount = event.isShiftClick() ? 16 : 1;
            player.getInventory().addItem(Items.create(item, amount));
            player.sendMessage(Items.mm("<#2E7D32>✦</#2E7D32> <gray>Received</gray> " + item.displayName() + " <dark_gray>x" + amount + "</dark_gray>"));
        });
    }

    private static final class Holder implements InventoryHolder {
        Inventory inventory;

        @Override
        public Inventory getInventory() {
            return inventory;
        }
    }
}
