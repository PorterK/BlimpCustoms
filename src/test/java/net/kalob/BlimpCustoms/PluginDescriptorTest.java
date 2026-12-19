package net.kalob.BlimpCustoms;

import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.plugin.java.JavaPlugin;
import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PluginDescriptorTest {

    private static YamlConfiguration load(String name) throws Exception {
        try (InputStream in = PluginDescriptorTest.class.getClassLoader().getResourceAsStream(name)) {
            assertNotNull(in, name + " missing");
            return YamlConfiguration.loadConfiguration(new InputStreamReader(in, StandardCharsets.UTF_8));
        }
    }

    @Test
    void mainClassExistsAndIsAPlugin() throws Exception {
        String main = load("plugin.yml").getString("main");
        assertEquals("net.kalob.BlimpCustoms.BlimpCustomsPlugin", main);
        Class<?> cls = Class.forName(main, false, getClass().getClassLoader());
        assertTrue(JavaPlugin.class.isAssignableFrom(cls));
    }

    @Test
    void targetsMinecraft26_4_1() throws Exception {
        assertEquals("26.4.1", load("plugin.yml").getString("api-version"));
    }

    @Test
    void versionWasFilledInByTheBuild() throws Exception {
        String version = load("plugin.yml").getString("version");
        assertNotNull(version);
        assertFalse(version.contains("${"), "version placeholder was not expanded: " + version);
    }

    @Test
    void commandsAndPermissionsAreDeclared() throws Exception {
        YamlConfiguration yml = load("plugin.yml");
        assertTrue(yml.isConfigurationSection("commands.blimp"));
        assertEquals("true", yml.getString("permissions.blimpcustoms.use.default"));
        assertEquals("op", yml.getString("permissions.blimpcustoms.catalog.default"));
        assertEquals("op", yml.getString("permissions.blimpcustoms.admin.default"));
    }

    @Test
    void defaultConfigHasExpectedDefaults() throws Exception {
        YamlConfiguration config = load("config.yml");
        assertTrue(config.getBoolean("resource-pack.send-on-join"));
        assertFalse(config.getBoolean("resource-pack.required"));
        assertTrue(config.getBoolean("decorations.emit-light"));
        assertTrue(config.getBoolean("decorations.particles"));
        assertTrue(config.getBoolean("decorations.wrappable-gifts"));
        assertTrue(config.getBoolean("decorations.tree-music"));
        assertTrue(config.getBoolean("recipes.enabled"));
        assertTrue(config.getBoolean("recipes.unlock-on-join"));
        assertTrue(config.getStringList("decorations.disabled-worlds").isEmpty());
    }
}
