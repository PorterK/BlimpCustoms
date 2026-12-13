package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Tag;
import org.bukkit.entity.Player;
import org.bukkit.inventory.RecipeChoice;
import org.bukkit.inventory.ShapedRecipe;
import org.bukkit.inventory.recipe.CraftingBookCategory;

import java.util.ArrayList;
import java.util.List;

/**
 * Registers survival-friendly crafting recipes for BlimpCustoms items and unlocks them
 * in players' recipe books when configured.
 */
final class Recipes {

    private final List<NamespacedKey> registeredKeys = new ArrayList<>();

    void registerAll() {
        unregisterAll();

        // Christmas Tree: gold ingot star, spruce leaves boughs, torch fairy lights, flower pot base
        register(shaped("christmas_tree", CustomItem.CHRISTMAS_TREE, 1,
                " G ",
                "STS",
                "SPS")
                .setIngredient('G', Material.GOLD_INGOT)
                .setIngredient('S', Material.SPRUCE_LEAVES)
                .setIngredient('T', Material.TORCH)
                .setIngredient('P', Material.FLOWER_POT));

        // Christmas Gift (Random 1-of-10 painting-style) x2: string bow, paper wrap, any wool box
        register(shaped("christmas_gift", CustomItem.CHRISTMAS_GIFT, 2,
                " S ",
                "PWP",
                "PPP")
                .setIngredient('S', Material.STRING)
                .setIngredient('P', Material.PAPER)
                .setIngredient('W', new RecipeChoice.MaterialChoice(Tag.WOOL)));

        // Holiday Wreath: hollow spruce-leaves ring with sweet berries & red wool bow
        register(shaped("holiday_wreath", CustomItem.HOLIDAY_WREATH, 1,
                "SBS",
                "S S",
                "SRS")
                .setIngredient('S', Material.SPRUCE_LEAVES)
                .setIngredient('B', Material.SWEET_BERRIES)
                .setIngredient('R', Material.RED_WOOL));

        // Festive String Lights x4: string cord with glowstone & redstone bulbs
        register(shaped("string_lights", CustomItem.STRING_LIGHTS, 4,
                "SSS",
                "GRG")
                .setIngredient('S', Material.STRING)
                .setIngredient('G', Material.GLOWSTONE_DUST)
                .setIngredient('R', Material.REDSTONE));

        // Festive Snowman: black wool top hat, carrot nose, red wool scarf, stacked snow blocks
        register(shaped("festive_snowman", CustomItem.FESTIVE_SNOWMAN, 1,
                " H ",
                "CSR",
                " S ")
                .setIngredient('H', Material.BLACK_WOOL)
                .setIngredient('C', Material.CARROT)
                .setIngredient('S', Material.SNOW_BLOCK)
                .setIngredient('R', Material.RED_WOOL));

        // Festive Wreath Door: spruce door dressed with spruce leaves, sweet berries & red wool bow
        register(shaped("wreath_door", CustomItem.WREATH_DOOR, 1,
                " B ",
                "SDS",
                " R ")
                .setIngredient('B', Material.SWEET_BERRIES)
                .setIngredient('S', Material.SPRUCE_LEAVES)
                .setIngredient('D', Material.SPRUCE_DOOR)
                .setIngredient('R', Material.RED_WOOL));
    }

    void unregisterAll() {
        for (NamespacedKey key : registeredKeys) {
            Bukkit.removeRecipe(key);
        }
        registeredKeys.clear();
    }

    void unlockFor(Player player) {
        if (!registeredKeys.isEmpty()) {
            player.discoverRecipes(registeredKeys);
        }
    }

    List<NamespacedKey> keys() {
        return List.copyOf(registeredKeys);
    }

    private ShapedRecipe shaped(String recipeId, CustomItem result, int amount, String... rows) {
        NamespacedKey key = new NamespacedKey(CustomItem.NAMESPACE, "craft_" + recipeId);
        ShapedRecipe recipe = new ShapedRecipe(key, Items.create(result, amount));
        recipe.shape(rows);
        recipe.setCategory(CraftingBookCategory.BUILDING);
        recipe.setGroup(CustomItem.NAMESPACE);
        return recipe;
    }

    private void register(ShapedRecipe recipe) {
        NamespacedKey key = recipe.getKey();
        Bukkit.removeRecipe(key);
        if (Bukkit.addRecipe(recipe)) {
            registeredKeys.add(key);
        }
    }
}
