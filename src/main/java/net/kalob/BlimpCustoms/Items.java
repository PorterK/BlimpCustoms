package net.kalob.BlimpCustoms;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemFlag;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/**
 * Helpers for MiniMessage text and building custom-model Christmas items.
 */
final class Items {

    static final MiniMessage MM = MiniMessage.miniMessage();
    static final NamespacedKey ITEM_ID_KEY = new NamespacedKey(CustomItem.NAMESPACE, "item_id");

    private Items() {}

    static Component mm(String miniMessage) {
        return MM.deserialize(miniMessage).decoration(TextDecoration.ITALIC, false);
    }

    static ItemStack create(CustomItem item, int amount) {
        int clamped = Math.max(1, Math.min(64, amount));
        ItemStack stack = new ItemStack(item.baseMaterial(), clamped);
        stack.editMeta(meta -> {
            meta.displayName(mm(item.displayName()));
            List<Component> lore = new ArrayList<>(item.lore().size());
            for (String line : item.lore()) {
                lore.add(mm(line));
            }
            meta.lore(lore);
            meta.setItemModel(item.modelKey());
            meta.addItemFlags(ItemFlag.values());
            meta.getPersistentDataContainer().set(ITEM_ID_KEY, PersistentDataType.STRING, item.id());
        });
        return stack;
    }

    static ItemStack create(CustomItem item) {
        return create(item, 1);
    }

    static Optional<CustomItem> identify(ItemStack stack) {
        if (stack == null || stack.getType().isAir()) return Optional.empty();
        ItemMeta meta = stack.getItemMeta();
        if (meta == null) return Optional.empty();
        String id = meta.getPersistentDataContainer().get(ITEM_ID_KEY, PersistentDataType.STRING);
        return CustomItem.byId(id);
    }

    static ItemStack icon(Material material, String name, String... lore) {
        ItemStack stack = new ItemStack(material, 1);
        stack.editMeta(meta -> {
            meta.displayName(mm(name));
            if (lore.length > 0) {
                List<Component> lines = new ArrayList<>(lore.length);
                for (String line : lore) lines.add(mm(line));
                meta.lore(lines);
            }
            meta.addItemFlags(ItemFlag.values());
        });
        return stack;
    }

    static ItemStack filler(Material pane) {
        return icon(pane, " ");
    }
}
