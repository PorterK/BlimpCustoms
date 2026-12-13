package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.command.TabCompleter;
import org.bukkit.entity.Player;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;

/**
 * {@code /christmas} (aliases: {@code /xmas}, {@code /cd}) command handler.
 */
final class DecorCommand implements CommandExecutor, TabCompleter {

    private final BlimpCustomsPlugin plugin;
    private final CatalogMenu catalogMenu;

    DecorCommand(BlimpCustomsPlugin plugin, CatalogMenu catalogMenu) {
        this.plugin = plugin;
        this.catalogMenu = catalogMenu;
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (args.length == 0 || args[0].equalsIgnoreCase("menu")) {
            if (!(sender instanceof Player player)) {
                sender.sendMessage(Items.mm("<gray>Use /blimp give <item> <player> [amount] from console.</gray>"));
                return true;
            }
            if (!player.hasPermission("blimpcustoms.catalog")) {
                player.sendMessage(Items.mm("<#E53935>You don't have permission to open the catalog.</#E53935>"));
                return true;
            }
            catalogMenu.open(player);
            return true;
        }

        String sub = args[0].toLowerCase(Locale.ROOT);
        switch (sub) {
            case "list" -> {
                sender.sendMessage(Items.mm("<#C62828><bold>BlimpCustoms</bold></#C62828> <gray>items:</gray>"));
                for (CustomItem item : CustomItem.values()) {
                    sender.sendMessage(Items.mm(" <dark_gray>•</dark_gray> <white>" + item.id() + "</white> <dark_gray>—</dark_gray> " + item.displayName()));
                }
            }
            case "pack" -> {
                if (!(sender instanceof Player player)) {
                    sender.sendMessage("Only players can receive the resource pack.");
                    return true;
                }
                plugin.sendResourcePack(player, true);
            }
            case "give" -> handleGive(sender, args);
            case "reload" -> {
                if (!sender.hasPermission("blimpcustoms.admin")) {
                    sender.sendMessage(Items.mm("<#E53935>You don't have permission to reload BlimpCustoms.</#E53935>"));
                    return true;
                }
                plugin.reload();
                sender.sendMessage(Items.mm("<#2E7D32>BlimpCustoms config reloaded.</#2E7D32>"));
            }
            default -> sender.sendMessage(Items.mm("<gray>Usage: /" + label + " [menu|give|pack|list|reload]</gray>"));
        }
        return true;
    }

    private void handleGive(CommandSender sender, String[] args) {
        if (!sender.hasPermission("blimpcustoms.admin")) {
            sender.sendMessage(Items.mm("<#E53935>You don't have permission to give items.</#E53935>"));
            return;
        }
        if (args.length < 2) {
            sender.sendMessage(Items.mm("<gray>Usage: /blimp give <item> [player] [amount]</gray>"));
            return;
        }

        Optional<CustomItem> found = CustomItem.byId(args[1]);
        if (found.isEmpty()) {
            sender.sendMessage(Items.mm("<#E53935>Unknown item:</#E53935> <white>" + args[1] + "</white>. <gray>Try /blimp list.</gray>"));
            return;
        }

        Player target;
        int amount = 1;
        if (args.length >= 3) {
            target = Bukkit.getPlayerExact(args[2]);
            if (target == null) {
                // Allow `/christmas give christmas_tree 4` for self.
                try {
                    amount = Integer.parseInt(args[2]);
                    if (sender instanceof Player self) {
                        target = self;
                    } else {
                        sender.sendMessage(Items.mm("<#E53935>Player not found:</#E53935> " + args[2]));
                        return;
                    }
                } catch (NumberFormatException e) {
                    sender.sendMessage(Items.mm("<#E53935>Player not found:</#E53935> " + args[2]));
                    return;
                }
            } else if (args.length >= 4) {
                try {
                    amount = Math.max(1, Math.min(64, Integer.parseInt(args[3])));
                } catch (NumberFormatException e) {
                    sender.sendMessage(Items.mm("<#E53935>Invalid amount:</#E53935> " + args[3]));
                    return;
                }
            }
        } else if (sender instanceof Player self) {
            target = self;
        } else {
            sender.sendMessage("Specify a target player from console.");
            return;
        }

        CustomItem item = found.get();
        target.getInventory().addItem(Items.create(item, amount));
        sender.sendMessage(Items.mm("<#2E7D32>✦ Gave</#2E7D32> " + item.displayName() + " <dark_gray>x" + amount + "</dark_gray> <gray>to " + target.getName() + ".</gray>"));
    }

    @Override
    public List<String> onTabComplete(CommandSender sender, Command command, String alias, String[] args) {
        if (args.length == 1) {
            List<String> subs = new ArrayList<>(List.of("list", "pack"));
            if (sender.hasPermission("blimpcustoms.catalog")) subs.add("menu");
            if (sender.hasPermission("blimpcustoms.admin")) {
                subs.add("give");
                subs.add("reload");
            }
            return prefix(subs, args[0]);
        }
        if (args.length == 2 && args[0].equalsIgnoreCase("give") && sender.hasPermission("blimpcustoms.admin")) {
            List<String> ids = Arrays.stream(CustomItem.values()).map(CustomItem::id).toList();
            return prefix(ids, args[1]);
        }
        if (args.length == 3 && args[0].equalsIgnoreCase("give") && sender.hasPermission("blimpcustoms.admin")) {
            List<String> names = Bukkit.getOnlinePlayers().stream().map(Player::getName).toList();
            return prefix(names, args[2]);
        }
        return List.of();
    }

    private static List<String> prefix(List<String> options, String typed) {
        String lower = typed.toLowerCase(Locale.ROOT);
        return options.stream().filter(s -> s.toLowerCase(Locale.ROOT).startsWith(lower)).toList();
    }
}
