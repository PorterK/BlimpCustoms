package net.kalob.BlimpCustoms;

import net.kyori.adventure.text.serializer.legacy.LegacyComponentSerializer;
import org.bukkit.command.PluginCommand;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

/**
 * BlimpCustoms: festive 3D Christmas decorations backed by a custom Minecraft 26.4.1
 * resource pack (item_model components) and paired ItemDisplay + Interaction entities.
 */
public final class BlimpCustomsPlugin extends JavaPlugin {

    private static final UUID PACK_UUID = UUID.nameUUIDFromBytes("net.kalob.BlimpCustoms.pack".getBytes(StandardCharsets.UTF_8));

    private final Set<String> disabledWorlds = new HashSet<>();
    private boolean sendPackOnJoin = true;
    private boolean packRequired = false;
    private String packUrl = "";
    private byte[] packSha1 = null;
    private String packPrompt = "";
    private boolean emitLight = true;
    private boolean particles = true;
    private boolean wrappableGifts = true;
    private boolean treeMusicEnabled = true;
    private float treeMusicVolume = 0.75f;
    private boolean recipesEnabled = true;
    private boolean unlockRecipesOnJoin = true;

    private DecorationManager decorations;
    private TreeMusic treeMusic;
    private Recipes recipes;

    @Override
    public void onEnable() {
        saveDefaultConfig();
        recipes = new Recipes();
        reload();

        treeMusic = new TreeMusic(this);
        decorations = new DecorationManager(this);
        decorations.startAmbientGlow();
        CatalogMenu catalogMenu = new CatalogMenu(this);

        getServer().getPluginManager().registerEvents(new DecorListener(this, decorations), this);
        getServer().getPluginManager().registerEvents(catalogMenu, this);
        getServer().getScheduler().runTask(this, decorations::syncLoadedLights);

        PluginCommand command = getCommand("blimp");
        if (command != null) {
            DecorCommand handler = new DecorCommand(this, catalogMenu);
            command.setExecutor(handler);
            command.setTabCompleter(handler);
        }

        if (Boolean.getBoolean(SelfTest.PROPERTY)) {
            getLogger().warning("Self-test mode enabled: the server will shut down when the test finishes.");
            new SelfTest(this).start();
        }
    }

    @Override
    public void onDisable() {
        if (decorations != null) {
            decorations.stopAmbientGlow();
        }
        if (treeMusic != null) {
            treeMusic.stopAll();
        }
        if (recipes != null) {
            recipes.unregisterAll();
        }
    }

    public void reload() {
        reloadConfig();
        sendPackOnJoin = getConfig().getBoolean("resource-pack.send-on-join", true);
        packRequired = getConfig().getBoolean("resource-pack.required", false);
        packUrl = getConfig().getString("resource-pack.url", "").trim();
        packSha1 = parseHexSha1(getConfig().getString("resource-pack.sha1", ""));
        packPrompt = getConfig().getString(
                "resource-pack.prompt",
                "<#E53935>BlimpCustoms</#E53935> <gray>adds custom 3D holiday models!</gray>"
        );

        emitLight = getConfig().getBoolean("decorations.emit-light", true);
        particles = getConfig().getBoolean("decorations.particles", true);
        wrappableGifts = getConfig().getBoolean("decorations.wrappable-gifts", true);
        treeMusicEnabled = getConfig().getBoolean("decorations.tree-music", true);
        treeMusicVolume = (float) Math.max(0.05, Math.min(2.0, getConfig().getDouble("decorations.tree-music-volume", 0.75)));
        if (!treeMusicEnabled && treeMusic != null) {
            treeMusic.stopAll();
        }

        recipesEnabled = getConfig().getBoolean("recipes.enabled", true);
        unlockRecipesOnJoin = getConfig().getBoolean("recipes.unlock-on-join", true);
        if (recipes != null) {
            if (recipesEnabled) {
                recipes.registerAll();
                if (unlockRecipesOnJoin) {
                    getServer().getOnlinePlayers().forEach(recipes::unlockFor);
                }
            } else {
                recipes.unregisterAll();
            }
        }

        disabledWorlds.clear();
        for (String world : getConfig().getStringList("decorations.disabled-worlds")) {
            disabledWorlds.add(world.toLowerCase(Locale.ROOT));
        }

        if (decorations != null) {
            decorations.syncLoadedLights();
        }
    }

    public void sendResourcePack(Player player, boolean notifyIfUnconfigured) {
        if (packUrl.isEmpty()) {
            if (notifyIfUnconfigured) {
                player.sendMessage(Items.mm("<#FFB300>No resource pack URL is configured in config.yml yet.</#FFB300>"));
            }
            return;
        }
        String prompt = LegacyComponentSerializer.legacySection().serialize(Items.mm(packPrompt));
        player.addResourcePack(PACK_UUID, packUrl, packSha1, prompt, packRequired);
    }

    public DecorationManager decorations() {
        return decorations;
    }

    public TreeMusic treeMusic() {
        return treeMusic;
    }

    public Recipes recipes() {
        return recipes;
    }

    public boolean recipesEnabled() {
        return recipesEnabled;
    }

    public boolean unlockRecipesOnJoin() {
        return unlockRecipesOnJoin;
    }

    public boolean sendPackOnJoin() {
        return sendPackOnJoin;
    }

    public boolean emitLight() {
        return emitLight;
    }

    public boolean particles() {
        return particles;
    }

    public boolean wrappableGifts() {
        return wrappableGifts;
    }

    public boolean treeMusicEnabled() {
        return treeMusicEnabled;
    }

    public float treeMusicVolume() {
        return treeMusicVolume;
    }

    public boolean isWorldDisabled(String worldName) {
        return disabledWorlds.contains(worldName.toLowerCase(Locale.ROOT));
    }

    static byte[] parseHexSha1(String hex) {
        if (hex == null) return null;
        String clean = hex.trim();
        if (clean.length() != 40) return null;
        byte[] bytes = new byte[20];
        for (int i = 0; i < 20; i++) {
            int hi = Character.digit(clean.charAt(i * 2), 16);
            int lo = Character.digit(clean.charAt(i * 2 + 1), 16);
            if (hi < 0 || lo < 0) return null;
            bytes[i] = (byte) ((hi << 4) | lo);
        }
        return bytes;
    }
}
