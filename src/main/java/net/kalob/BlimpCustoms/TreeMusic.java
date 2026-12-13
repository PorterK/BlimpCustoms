package net.kalob.BlimpCustoms;

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.SoundCategory;
import org.bukkit.World;
import org.bukkit.entity.Interaction;
import org.bukkit.scheduler.BukkitTask;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;
import java.util.random.RandomGenerator;

/**
 * Plays full-form note-block Christmas arrangements on auto-shuffle from placed Christmas Trees
 * using Minecraft bells, chimes, harps, bass, and pitch-colored {@link Particle#NOTE} effects.
 */
public final class TreeMusic {

    /** Pure instrument enum decoupled from Bukkit's runtime Sound registry so tunes are unit-testable. */
    public enum Instrument {
        BELL,
        CHIME,
        HARP,
        BASS;

        Sound toBukkitSound() {
            return switch (this) {
                case BELL -> Sound.BLOCK_NOTE_BLOCK_BELL;
                case CHIME -> Sound.BLOCK_NOTE_BLOCK_CHIME;
                case HARP -> Sound.BLOCK_NOTE_BLOCK_HARP;
                case BASS -> Sound.BLOCK_NOTE_BLOCK_BASS;
            };
        }
    }

    /** A single scheduled note event inside a track. */
    public record NoteEvent(int tick, Instrument instrument, int semitone, float volumeScale) {
        public NoteEvent {
            if (tick < 0) throw new IllegalArgumentException("tick must be >= 0");
            if (semitone < 0 || semitone > 24) {
                throw new IllegalArgumentException("Minecraft note block semitone must be in [0, 24]: " + semitone);
            }
        }
    }

    /** Ten full-form holiday arrangements for Minecraft's 2-octave note block range (F#3=0 .. F#5=24). */
    public enum Tune {
        JINGLE_BELLS("Jingle Bells", buildJingleBells()),
        JINGLE_BELL_ROCK("Jingle Bell Rock", buildJingleBellRock()),
        RUDOLPH("Rudolph the Red-Nosed Reindeer", buildRudolph()),
        HOLLY_JOLLY("Have a Holly Jolly Christmas", buildHollyJolly()),
        WHITE_CHRISTMAS("White Christmas", buildWhiteChristmas()),
        FROSTY("Frosty the Snowman", buildFrosty()),
        O_CHRISTMAS_TREE("O Christmas Tree", buildOChristmasTree()),
        WE_WISH_YOU("We Wish You a Merry Christmas", buildWeWishYou()),
        SILENT_NIGHT("Silent Night", buildSilentNight()),
        DECK_THE_HALLS("Deck the Halls", buildDeckTheHalls());

        private final String title;
        private final List<NoteEvent> notes;
        private final int lengthTicks;

        Tune(String title, TuneData data) {
            this.title = title;
            this.notes = List.copyOf(data.notes());
            this.lengthTicks = data.lengthTicks();
        }

        public String title() {
            return title;
        }

        public List<NoteEvent> notes() {
            return notes;
        }

        public int lengthTicks() {
            return lengthTicks;
        }
    }

    private record TuneData(List<NoteEvent> notes, int lengthTicks) {}

    private static final class ActivePlayback {
        final UUID treeEntityId;
        final Deque<Tune> queue = new ArrayDeque<>();
        Tune tune;
        int tick;
        BukkitTask task;

        ActivePlayback(UUID treeEntityId, Tune first, List<Tune> remaining) {
            this.treeEntityId = treeEntityId;
            this.tune = first;
            this.queue.addAll(remaining);
        }
    }

    private final BlimpCustomsPlugin plugin;
    private final Map<UUID, ActivePlayback> active = new ConcurrentHashMap<>();

    public TreeMusic(BlimpCustomsPlugin plugin) {
        this.plugin = plugin;
    }

    /**
     * Toggles shuffled holiday music on a placed Christmas Tree.
     * Starting playback shuffles all 10 full-form tracks and advances automatically from track
     * to track without repeats until the entire playlist finishes; clicking again turns music off.
     *
     * @return the first shuffled {@link Tune} if started, or {@code null} if turned off.
     */
    public Tune toggleShuffle(Interaction treeHitbox) {
        UUID id = treeHitbox.getUniqueId();
        if (active.containsKey(id)) {
            stop(id);
            return null;
        }
        List<Tune> order = shuffledOrder(ThreadLocalRandom.current(), null);
        Tune first = order.getFirst();
        start(treeHitbox, first, order.subList(1, order.size()));
        return first;
    }

    /** Builds a freshly shuffled 10-song bag, avoiding {@code avoidFirst} as the opening track. */
    static List<Tune> shuffledOrder(RandomGenerator rng, Tune avoidFirst) {
        List<Tune> bag = new ArrayList<>(List.of(Tune.values()));
        for (int i = bag.size() - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            Collections.swap(bag, i, j);
        }
        if (avoidFirst != null && bag.size() > 1 && bag.getFirst() == avoidFirst) {
            Collections.swap(bag, 0, bag.size() - 1);
        }
        return bag;
    }

    public boolean isPlaying(UUID treeEntityId) {
        return active.containsKey(treeEntityId);
    }

    public Tune currentTune(UUID treeEntityId) {
        ActivePlayback playback = active.get(treeEntityId);
        return playback == null ? null : playback.tune;
    }

    public void start(Interaction treeHitbox, Tune tune) {
        List<Tune> rest = shuffledOrder(ThreadLocalRandom.current(), tune);
        rest.remove(tune);
        start(treeHitbox, tune, rest);
    }

    private void start(Interaction treeHitbox, Tune first, List<Tune> queued) {
        UUID id = treeHitbox.getUniqueId();
        stop(id);

        ActivePlayback playback = new ActivePlayback(id, first, queued);
        active.put(id, playback);

        playback.task = Bukkit.getScheduler().runTaskTimer(plugin, () -> {
            if (!plugin.treeMusicEnabled() || !treeHitbox.isValid() || !treeHitbox.getLocation().isChunkLoaded()) {
                stop(id);
                return;
            }
            World world = treeHitbox.getWorld();
            Location soundLoc = treeHitbox.getLocation().clone().add(0.0, 1.35, 0.0);
            float masterVolume = plugin.treeMusicVolume();
            int now = playback.tick;

            for (NoteEvent ev : playback.tune.notes()) {
                if (ev.tick() == now) {
                    float pitch = semitoneToPitch(ev.semitone());
                    world.playSound(soundLoc, ev.instrument().toBukkitSound(), SoundCategory.RECORDS,
                            masterVolume * ev.volumeScale(), pitch);
                    if (plugin.particles() && ev.instrument() != Instrument.BASS) {
                        double ox = (Math.sin(now * 0.7) * 0.45);
                        double oz = (Math.cos(now * 0.7) * 0.45);
                        Location noteLoc = soundLoc.clone().add(ox, 0.35 + (ev.semitone() % 5) * 0.12, oz);
                        // Minecraft NOTE particle maps offsetX in [0..1] to the 25 rainbow note colors.
                        world.spawnParticle(Particle.NOTE, noteLoc, 0, ev.semitone() / 24.0, 0.0, 0.0, 1.0);
                    }
                }
            }

            if (plugin.particles() && now % 12 == 0) {
                world.spawnParticle(Particle.END_ROD, soundLoc, 1, 0.35, 0.45, 0.35, 0.01);
            }

            playback.tick = now + 1;
            if (playback.tick >= playback.tune.lengthTicks()) {
                if (playback.queue.isEmpty()) {
                    playback.queue.addAll(shuffledOrder(ThreadLocalRandom.current(), playback.tune));
                }
                playback.tune = playback.queue.removeFirst();
                playback.tick = 0;
                var toast = Items.mm("<#FFD54F>♪</#FFD54F> <gray>Up next:</gray> <#66BB6A>" + playback.tune.title() + "</#66BB6A>");
                for (var player : world.getPlayers()) {
                    if (player.getLocation().distanceSquared(soundLoc) <= 14.0 * 14.0) {
                        player.sendActionBar(toast);
                    }
                }
            }
        }, 0L, 1L);
    }

    public void stop(UUID treeEntityId) {
        ActivePlayback removed = active.remove(treeEntityId);
        if (removed != null && removed.task != null) {
            removed.task.cancel();
        }
    }

    public void stopAll() {
        for (ActivePlayback playback : active.values()) {
            if (playback.task != null) playback.task.cancel();
        }
        active.clear();
    }

    /** Converts a Minecraft note block semitone [0..24] to a Bukkit sound pitch [0.5..2.0]. */
    public static float semitoneToPitch(int semitone) {
        return (float) Math.pow(2.0, (semitone - 12) / 12.0);
    }

    // ---- Note constants (Minecraft note block scale: F#3 = 0 .. F#5 = 24) ----
    private static final int G3 = 1, A3 = 3, B3 = 5;
    private static final int C4 = 6, D4 = 8, DS4 = 9, E4 = 10, F4 = 11, FS4 = 12, G4 = 13, A4 = 15, B4 = 17;
    private static final int C5 = 18, D5 = 20, E5 = 22, F5 = 23;
    private static final int TRACK_GAP_TICKS = 45; // ~2.25s cozy breath between shuffled songs

    private static final class ScoreBuilder {
        final ArrayList<NoteEvent> list = new ArrayList<>();
        int cursor = 0;

        ScoreBuilder note(Instrument inst, int semi, int stepTicks, Integer bassSemi) {
            list.add(new NoteEvent(cursor, inst, semi, 1.0f));
            if (bassSemi != null) {
                list.add(new NoteEvent(cursor, Instrument.BASS, bassSemi, 0.55f));
            }
            cursor += stepTicks;
            return this;
        }

        ScoreBuilder note(Instrument inst, int semi, int stepTicks) {
            return note(inst, semi, stepTicks, null);
        }

        ScoreBuilder chord(Instrument inst, int s1, int s2, int stepTicks, Integer bassSemi) {
            list.add(new NoteEvent(cursor, inst, s1, 1.0f));
            list.add(new NoteEvent(cursor, Instrument.HARP, s2, 0.65f));
            if (bassSemi != null) {
                list.add(new NoteEvent(cursor, Instrument.BASS, bassSemi, 0.55f));
            }
            cursor += stepTicks;
            return this;
        }

        ScoreBuilder rest(int ticks) {
            cursor += ticks;
            return this;
        }

        TuneData finish(int tailPauseTicks) {
            return new TuneData(list, cursor + tailPauseTicks);
        }
    }

    // ------------------------------------------------------------------
    // 1. Jingle Bells — Full Verse ("Dashing through the snow") + 2x Chorus
    // ------------------------------------------------------------------
    private static TuneData buildJingleBells() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int q = 6;
        int h = 12;

        Runnable chorus = () -> {
            // Jingle bells, jingle bells, jingle all the way!
            s.note(bell, E4, q, C4).note(bell, E4, q).note(bell, E4, h, G3);
            s.note(bell, E4, q, C4).note(bell, E4, q).note(bell, E4, h, G3);
            s.note(bell, E4, q, C4).note(bell, G4, q).note(bell, C4, q + 3, G3).note(bell, D4, q - 3);
            s.chord(bell, E4, C4, h * 2, C4);

            // Oh what fun it is to ride in a one-horse open sleigh!
            s.note(chime, F4, q, F4).note(chime, F4, q).note(chime, F4, q + 3, C4).note(chime, F4, q - 3);
            s.note(chime, F4, q, C4).note(chime, E4, q).note(chime, E4, q, G3).note(chime, E4, q / 2).note(chime, E4, q / 2);
            s.note(chime, E4, q, D4).note(chime, D4, q).note(chime, D4, q, A3).note(chime, E4, q);
            s.note(chime, D4, h, G3).note(bell, G4, h, G3);

            // Repeat chorus with big ending!
            s.note(bell, E4, q, C4).note(bell, E4, q).note(bell, E4, h, G3);
            s.note(bell, E4, q, C4).note(bell, E4, q).note(bell, E4, h, G3);
            s.note(bell, E4, q, C4).note(bell, G4, q).note(bell, C4, q + 3, G3).note(bell, D4, q - 3);
            s.chord(bell, E4, C4, h * 2, C4);

            s.note(chime, F4, q, F4).note(chime, F4, q).note(chime, F4, q + 3, C4).note(chime, F4, q - 3);
            s.note(chime, F4, q, C4).note(chime, E4, q).note(chime, E4, q, G3).note(chime, E4, q / 2).note(chime, E4, q / 2);
            s.note(bell, G4, q, G3).note(bell, G4, q).note(bell, F4, q, D4).note(bell, D4, q);
            s.chord(bell, C4, G4, h * 2, C4);
        };

        // Verse: Dashing through the snow, in a one-horse open sleigh
        s.note(harp, G3, q, C4).note(bell, E4, q).note(bell, D4, q, G3).note(bell, C4, q);
        s.chord(bell, G3, C4, h + q, C4).note(harp, G3, q / 2).note(harp, G3, q / 2);
        s.note(harp, G3, q, C4).note(bell, E4, q).note(bell, D4, q, G3).note(bell, C4, q);
        s.chord(bell, A3, F4, h * 2, F4);

        // O'er the fields we go, laughing all the way
        s.note(harp, A3, q, F4).note(bell, F4, q).note(bell, E4, q, C4).note(bell, D4, q);
        s.chord(bell, B3, G4, h * 2, G3);
        s.note(bell, G4, q, G3).note(bell, G4, q).note(bell, F4, q, D4).note(bell, D4, q);
        s.chord(bell, E4, C4, h * 2, C4);

        // Bells on bobtails ring, making spirits bright
        s.note(harp, G3, q, C4).note(chime, E4, q).note(chime, D4, q, G3).note(chime, C4, q);
        s.chord(chime, G3, C4, h * 2, C4);
        s.note(harp, G3, q, C4).note(chime, E4, q).note(chime, D4, q, G3).note(chime, C4, q);
        s.chord(chime, A3, F4, h + q, F4).note(harp, A3, q);

        // What fun it is to ride and sing a sleighing song tonight! Oh!
        s.note(harp, A3, q, F4).note(chime, F4, q).note(chime, E4, q, C4).note(chime, D4, q);
        s.note(bell, G4, q, G3).note(bell, G4, q).note(bell, G4, q, D4).note(bell, G4, q);
        s.note(bell, A4, q, G3).note(bell, G4, q).note(bell, F4, q, D4).note(bell, D4, q);
        s.chord(bell, C4, E4, h, C4).note(bell, G4, h, G3);

        chorus.run();
        s.rest(q);
        chorus.run();

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 2. Jingle Bell Rock — Full A-A-Bridge-A + Finale Coda
    // ------------------------------------------------------------------
    private static TuneData buildJingleBellRock() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int swL = 5;
        int swS = 3;
        int q = 8;

        Runnable aSectionFirst = () -> {
            // Jingle bell, jingle bell, jingle bell rock!
            s.note(bell, C5, swL, C4).note(bell, C5, swS).note(bell, C5, q, G3);
            s.note(bell, B4, swL, C4).note(bell, B4, swS).note(bell, B4, q, G3);
            s.note(bell, A4, swL, A3).note(bell, B4, swS).note(bell, A4, swL, E4).chord(bell, E4, C4, q + swS, A3);

            // Jingle bells swing and jingle bells ring
            s.note(chime, A4, swL, A3).note(chime, B4, swS).note(chime, A4, swL, E4).note(chime, E4, q + swS, A3);
            s.note(chime, G4, swL, D4).note(chime, A4, swS).note(chime, B4, swL, A3).note(chime, A4, swS)
                    .chord(chime, F4, A4, q + swL, D4);

            // Snowin' and blowin' up bushels of fun, now the jingle hop has begun!
            s.note(harp, D4, swL, D4).note(harp, E4, swS).note(harp, F4, swL, A3).note(harp, G4, swS);
            s.note(bell, A4, swL, G3).note(bell, G4, swS).note(harp, D4, swL, D4).note(harp, E4, swS)
                    .note(bell, F4, swL, G3).note(bell, G4, q + swS, D4);
            s.note(chime, A4, swL, G3).note(chime, A4, swS).note(chime, A4, swL, D4).note(chime, A4, swS);
            s.note(bell, B4, swL, G3).note(bell, A4, swS).chord(bell, G4, B4, q * 2, G3);
        };

        Runnable aSectionResolve = () -> {
            // Jingle bell, jingle bell, jingle bell rock!
            s.note(bell, C5, swL, C4).note(bell, C5, swS).note(bell, C5, q, G3);
            s.note(bell, B4, swL, C4).note(bell, B4, swS).note(bell, B4, q, G3);
            s.note(bell, A4, swL, A3).note(bell, B4, swS).note(bell, A4, swL, E4).chord(bell, E4, C4, q + swS, A3);

            // Jingle bells chime in jingle bell time
            s.note(chime, A4, swL, A3).note(chime, B4, swS).note(chime, A4, swL, E4).note(chime, E4, q + swS, A3);
            s.note(chime, G4, swL, D4).note(chime, A4, swS).note(chime, B4, swL, A3).note(chime, A4, swS)
                    .chord(chime, F4, A4, q + swL, D4);

            // Dancin' and prancin' in Jingle Bell Square, in the frosty air!
            s.note(harp, D4, swL, D4).note(harp, E4, swS).note(harp, F4, swL, A3).note(harp, G4, swS);
            s.note(bell, A4, swL, G3).note(bell, G4, swS).note(bell, A4, swL, D4).note(bell, B4, swS)
                    .chord(bell, C5, E4, q + swL, C4);
            s.note(bell, A4, swL, F4).note(bell, B4, swS).note(bell, C5, swL, G3).note(bell, D5, swS);
            s.chord(bell, C5, E4, q * 2, C4);
        };

        aSectionFirst.run();
        aSectionResolve.run();

        // Bridge: What a bright time, it's the right time, to rock the night away!
        s.note(bell, F4, swL, F4).note(bell, A4, swS).chord(bell, C5, F4, q, F4)
                .note(bell, C5, swL, C4).note(bell, C5, swS).chord(bell, D5, F4, q, F4);
        s.note(chime, C5, swL, F4).note(chime, A4, swS).note(chime, C5, swL, C4).note(chime, A4, swS)
                .chord(bell, G4, E4, q * 2, C4);

        // Jingle bell time is a swell time, to go glidin' in a one-horse sleigh!
        s.note(bell, E4, swL, C4).note(bell, G4, swS).chord(bell, C5, E4, q, C4)
                .note(bell, C5, swL, G3).note(bell, B4, swS).chord(bell, A4, C4, q, A3);
        s.note(chime, G4, swL, D4).note(chime, FS4, swS).note(chime, G4, swL, A3).note(chime, A4, swS)
                .note(bell, B4, q, D4).chord(bell, A4, D4, q * 2, G3);

        // Giddy-up jingle horse, pick up your feet, jingle around the clock!
        s.note(chime, D4, swL, G3).note(chime, G4, swS).note(bell, B4, swL, G3).note(bell, A4, swS)
                .note(bell, G4, swL, D4).note(bell, A4, swS).note(bell, B4, q, G3);
        s.note(bell, A4, swL, D4).note(bell, G4, swS).note(bell, F4, swL, G3).note(bell, E4, swS)
                .chord(bell, D4, B3, q * 2, G3);

        // Final A section + "That's the jingle bell rock!" coda
        aSectionResolve.run();
        s.note(chime, A4, swL, F4).note(chime, B4, swS).note(bell, C5, swL, G3).note(bell, D5, swS)
                .chord(bell, C5, G4, q * 3, C4);

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 3. Rudolph the Red-Nosed Reindeer — Full A-A-Bridge-A
    // ------------------------------------------------------------------
    private static TuneData buildRudolph() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int e = 4;
        int q = 8;

        Runnable mainVerse = () -> {
            // Rudolph the red-nosed reindeer, had a very shiny nose
            s.note(bell, G4, e, C4).note(bell, A4, q).note(bell, G4, e, G3).note(bell, E4, q)
                    .note(bell, C5, q, C4).note(bell, A4, q).chord(bell, G4, E4, q * 2, G3);
            s.note(chime, G4, e, G3).note(chime, A4, e).note(chime, G4, e, D4).note(chime, A4, e)
                    .note(bell, G4, q, G3).note(bell, C5, q).chord(bell, B4, G4, q * 2, G3);

            // And if you ever saw it, you would even say it glows
            s.note(bell, F4, e, G3).note(bell, G4, q).note(bell, F4, e, D4).note(bell, D4, q)
                    .note(bell, B4, q, G3).note(bell, A4, q).chord(bell, G4, D4, q * 2, G3);
            s.note(chime, G4, e, C4).note(chime, A4, e).note(chime, G4, e, G3).note(chime, A4, e)
                    .note(bell, G4, q, C4).note(bell, A4, q).chord(bell, E4, C4, q * 2, C4);

            // All of the other reindeer, used to laugh and call him names
            s.note(bell, G4, e, C4).note(bell, A4, q).note(bell, G4, e, G3).note(bell, E4, q)
                    .note(bell, C5, q, C4).note(bell, A4, q).chord(bell, G4, E4, q * 2, G3);
            s.note(chime, G4, e, G3).note(chime, A4, e).note(chime, G4, e, D4).note(chime, A4, e)
                    .note(bell, G4, q, G3).note(bell, C5, q).chord(bell, B4, G4, q * 2, G3);

            // They never let poor Rudolph join in any reindeer games!
            s.note(bell, F4, e, G3).note(bell, G4, q).note(bell, F4, e, D4).note(bell, D4, q)
                    .note(bell, B4, q, G3).note(bell, A4, q).chord(bell, G4, D4, q * 2, G3);
            s.note(chime, G4, e, G3).note(chime, A4, e).note(chime, G4, e, D4).note(chime, A4, e)
                    .note(bell, G4, q, G3).note(bell, D5, q).chord(bell, C5, E4, q * 2, C4);
        };

        mainVerse.run();

        // Bridge: Then one foggy Christmas Eve, Santa came to say:
        s.note(harp, A4, q, F4).note(bell, A4, q, F4).note(bell, C5, q, C4).note(bell, A4, q)
                .note(bell, G4, q, C4).note(bell, E4, q).chord(bell, G4, C4, q * 2, C4);
        s.note(chime, F4, q, D4).note(chime, A4, q, D4).note(bell, G4, q, G3).note(bell, F4, q)
                .chord(bell, E4, C4, q * 4, C4);

        // "Rudolph with your nose so bright, won't you guide my sleigh tonight?"
        s.note(bell, D4, q, G3).note(bell, E4, q).note(bell, G4, q, D4).note(bell, A4, q)
                .note(bell, B4, q, G3).note(bell, B4, q).chord(bell, B4, G4, q * 2, G3);
        s.note(bell, C5, q, C4).note(bell, C5, q).note(bell, B4, q, G3).note(bell, A4, q)
                .note(bell, G4, q, D4).note(bell, F4, q).chord(bell, D4, G3, q * 2, G3);

        // Finale: Then how the reindeer loved him... You'll go down in history!
        s.note(bell, G4, e, C4).note(bell, A4, q).note(bell, G4, e, G3).note(bell, E4, q)
                .note(bell, C5, q, C4).note(bell, A4, q).chord(bell, G4, E4, q * 2, G3);
        s.note(chime, G4, e, G3).note(chime, A4, e).note(chime, G4, e, D4).note(chime, A4, e)
                .note(bell, G4, q, G3).note(bell, C5, q).chord(bell, B4, G4, q * 2, G3);
        s.note(bell, F4, e, G3).note(bell, G4, q).note(bell, F4, e, D4).note(bell, D4, q)
                .note(bell, B4, q, G3).note(bell, A4, q).chord(bell, G4, D4, q * 2, G3);
        s.note(chime, G4, e, G3).note(chime, A4, e).note(chime, G4, e, D4).note(chime, A4, e)
                .note(bell, G4, q, G3).note(bell, D5, q).chord(bell, C5, G4, q * 3, C4);

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 4. Have a Holly Jolly Christmas — Full A-A-Bridge-A
    // ------------------------------------------------------------------
    private static TuneData buildHollyJolly() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int swL = 5;
        int swS = 3;
        int q = 8;

        Runnable chorusA = () -> {
            // Have a holly, jolly Christmas, it's the best time of the year
            s.note(bell, E4, swL, C4).note(bell, G4, swS)
                    .note(bell, C5, q, C4).note(bell, C5, q, G3).note(bell, B4, q, C4).note(bell, B4, q, G3)
                    .chord(bell, A4, E4, q * 2, A3);
            s.note(chime, E4, swL, G3).note(chime, G4, swS)
                    .note(chime, B4, q, G3).note(chime, B4, q, D4).note(chime, A4, q, G3).note(chime, A4, q, D4)
                    .chord(chime, G4, D4, q * 2, G3);

            // I don't know if there'll be snow, but have a cup of cheer
            s.note(chime, E4, swL, C4).note(chime, F4, swS).note(bell, G4, q, C4).note(bell, G4, q, G3)
                    .note(bell, C5, q, F4).note(bell, B4, q, D4).note(bell, A4, q, F4);
            s.note(chime, F4, swL, D4).note(chime, A4, swS).note(bell, G4, q, G3).note(bell, E4, q)
                    .chord(bell, D4, B3, q * 2, G3);
        };

        Runnable chorusResolve = () -> {
            // Have a holly, jolly Christmas, and when you walk down the street
            s.note(bell, E4, swL, C4).note(bell, G4, swS)
                    .note(bell, C5, q, C4).note(bell, C5, q, G3).note(bell, B4, q, C4).note(bell, B4, q, G3)
                    .chord(bell, A4, E4, q * 2, A3);
            s.note(chime, E4, swL, G3).note(chime, G4, swS)
                    .note(chime, B4, q, G3).note(chime, B4, q, D4).note(chime, A4, q, G3).note(chime, A4, q, D4)
                    .chord(chime, G4, D4, q * 2, G3);

            // Say hello to friends you know and everyone you meet!
            s.note(chime, E4, swL, C4).note(chime, F4, swS).note(bell, G4, q, C4).note(bell, G4, q, G3)
                    .note(bell, C5, q, F4).note(bell, B4, q, D4).note(bell, A4, q, F4);
            s.note(bell, D4, q, G3).note(bell, G4, q, D4).note(bell, A4, q, G3).note(bell, B4, q, D4)
                    .chord(bell, C5, E4, q * 3, C4);
        };

        chorusA.run();
        chorusResolve.run();

        // Bridge: Oh ho the mistletoe, hung where you can see
        s.note(harp, C5, q, F4).note(bell, A4, q, C4).note(bell, C5, swL, F4).note(bell, A4, swS)
                .chord(bell, G4, E4, q * 2, C4);
        s.note(chime, G4, q, C4).note(chime, E4, q, G3).note(chime, G4, swL, C4).note(chime, E4, swS)
                .chord(bell, D4, B3, q * 2, G3);

        // Somebody waits for you, kiss her once for me!
        s.note(harp, C5, q, F4).note(bell, A4, q, C4).note(bell, C5, swL, F4).note(bell, A4, swS)
                .note(bell, G4, q, C4).note(bell, E4, q, G3);
        s.note(bell, D4, q, D4).note(bell, FS4, q, A3).note(bell, A4, q, D4)
                .chord(bell, G4, D4, q * 3, G3);

        // Final joyful chorus
        chorusResolve.run();

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 5. White Christmas — Complete A-B-A-C Classic Ballad
    // ------------------------------------------------------------------
    private static TuneData buildWhiteChristmas() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int q = 10;
        int h = 20;

        // First half: I'm dreaming of a white Christmas, just like the ones I used to know
        s.chord(bell, E4, C4, h + q, C4)
                .note(bell, F4, q / 2).note(bell, E4, q / 2).note(bell, DS4, q / 2).note(bell, E4, q / 2);
        s.chord(bell, F4, D4, h + q, D4).note(bell, FS4, q);
        s.chord(bell, G4, B3, h * 2, G3);

        s.note(harp, A4, q, F4).note(harp, B4, q, G3)
                .note(bell, C5, q, C4).note(bell, D5, q, G3)
                .note(bell, C5, q, C4).note(bell, B4, q, G3)
                .note(bell, A4, q, F4).chord(bell, G4, E4, h + q, C4);

        // Where the treetops glisten, and children listen, to hear sleigh bells in the snow
        s.note(harp, C4, q / 2, C4).note(harp, D4, q / 2)
                .note(bell, E4, q, C4).note(bell, E4, q).note(bell, E4, q, G3)
                .note(bell, A4, q, F4).chord(bell, G4, E4, h, C4);
        s.note(harp, C4, q / 2, F4).note(harp, D4, q / 2)
                .note(bell, E4, q, F4).note(bell, E4, q).note(bell, E4, q, C4)
                .note(bell, A4, q, F4).chord(bell, G4, D4, h, G3);

        s.note(bell, E4, q, C4).note(bell, F4, q, D4).note(bell, G4, q, E4).note(bell, C5, q, A3);
        s.note(bell, B4, q, D4).note(bell, A4, q, G3).chord(bell, G4, D4, h * 2, G3);

        // Second half: I'm dreaming of a white Christmas, with every Christmas card I write
        s.chord(chime, E4, C4, h + q, C4)
                .note(chime, F4, q / 2).note(chime, E4, q / 2).note(chime, DS4, q / 2).note(chime, E4, q / 2);
        s.chord(chime, F4, D4, h + q, D4).note(chime, FS4, q);
        s.chord(chime, G4, B3, h * 2, G3);

        s.note(harp, A4, q, F4).note(harp, B4, q, G3)
                .note(bell, C5, q, C4).note(bell, D5, q, G3)
                .note(bell, C5, q, C4).note(bell, B4, q, G3)
                .note(bell, A4, q, F4).chord(bell, G4, E4, h + q, C4);

        // May your days be merry and bright, and may all your Christmases be white!
        s.note(harp, C4, q / 2, C4).note(harp, D4, q / 2)
                .note(bell, E4, q, C4).note(bell, E4, q).note(bell, E4, q, G3)
                .note(bell, C5, q, F4).chord(bell, B4, G4, h, G3);
        s.note(bell, C4, q, C4).note(bell, D4, q, D4).note(bell, E4, q, E4).note(bell, A4, q, F4)
                .note(bell, G4, q, G3).note(bell, E4, q, C4).note(bell, D4, q, G3)
                .chord(bell, C4, G4, h * 2 + q, C4);

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 6. Frosty the Snowman — Full A-A-Bridge-A
    // ------------------------------------------------------------------
    private static TuneData buildFrosty() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int e = 4;
        int q = 8;

        Runnable verse = () -> {
            // Frosty the Snowman was a jolly happy soul
            s.chord(bell, G4, E4, q * 2, C4).note(bell, E4, q + e, G3).note(bell, F4, e)
                    .note(bell, G4, q, C4).chord(bell, C5, E4, q * 2, C4);
            s.note(chime, B4, e, F4).note(chime, C5, e).note(bell, D5, q, F4).note(bell, C5, q, C4)
                    .note(bell, B4, q, G3).note(bell, A4, q, D4).chord(bell, G4, E4, q * 2, C4);

            // With a corncob pipe and a button nose and two eyes made out of coal
            s.note(chime, B4, e, F4).note(chime, C5, e).note(bell, D5, q, F4).note(bell, C5, q, C4)
                    .note(bell, B4, q, G3).note(bell, A4, e, D4).note(bell, G4, e)
                    .note(bell, G4, q, E4).note(bell, E4, q, C4);
            s.note(bell, A4, q, F4).note(bell, G4, q, C4).note(bell, F4, q, D4).note(bell, E4, q, G3)
                    .note(bell, D4, q, G3).chord(bell, C4, G4, q * 2, C4);
        };

        // Verse 1 + Verse 2 ("Frosty the Snowman is a fairy tale they say...")
        verse.run();
        verse.run();

        // Bridge: There must have been some magic in that old silk hat they found
        s.note(harp, C5, q, F4).note(bell, A4, q, C4).note(bell, C5, q, F4).note(bell, A4, q)
                .note(bell, G4, q, C4).note(bell, E4, q, G3).chord(bell, G4, C4, q * 2, C4);
        s.note(chime, F4, q, D4).note(chime, A4, q, D4).note(bell, G4, q, G3).note(bell, F4, q)
                .chord(bell, E4, C4, q * 2, C4);

        // For when they placed it on his head, he began to dance around!
        s.note(harp, D4, e, G3).note(bell, G4, q, G3).note(bell, G4, e).note(bell, B4, q, D4).note(bell, A4, q)
                .note(bell, G4, q, G3).note(bell, B4, q, D4).chord(bell, D5, G4, q * 2, G3);
        s.note(bell, C5, q, C4).note(bell, B4, q, G3).note(bell, A4, q, D4).chord(bell, G4, D4, q * 2, G3);

        // Cheerful reprise verse!
        verse.run();
        s.chord(bell, C5, G4, q * 2, C4);

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 7. O Christmas Tree — Full Two-Verse Arrangement
    // ------------------------------------------------------------------
    private static TuneData buildOChristmasTree() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int e = 4;
        int q = 8;

        Runnable refrain = () -> {
            s.note(bell, D4, q, G3);
            s.note(bell, G4, q + e, G3).note(bell, G4, e).note(bell, G4, q, D4).note(bell, A4, q);
            s.note(bell, B4, q + e, G3).note(bell, B4, e).chord(bell, B4, G4, q * 2, G3);
            s.note(chime, B4, e, G3).note(chime, A4, e).note(chime, B4, q, D4)
                    .note(bell, C5, q, C4).note(bell, FS4, q, D4).note(bell, A4, q, D4)
                    .chord(bell, G4, B4, q * 2, G3);
        };

        Runnable middle = () -> {
            s.note(chime, D5, e, D4).note(chime, D5, e).note(bell, B4, q, G3).note(bell, E5, q, C4)
                    .note(bell, D5, e, G3).note(bell, D5, e).note(bell, C5, q, C4).note(bell, C5, q, G3);
            s.note(chime, C5, e, D4).note(chime, C5, e).note(bell, A4, q, D4).note(bell, D5, q, D4)
                    .note(bell, C5, e, D4).note(bell, C5, e).note(bell, B4, q, G3).note(bell, B4, q, D4);
        };

        refrain.run();
        refrain.run();
        middle.run();
        refrain.run();

        // Gentle second verse on harp + chime, building back to a grand bell finale
        s.note(harp, D4, q, G3);
        s.note(harp, G4, q + e, G3).note(harp, G4, e).note(harp, G4, q, D4).note(harp, A4, q);
        s.note(chime, B4, q + e, G3).note(chime, B4, e).chord(chime, B4, G4, q * 2, G3);
        s.note(harp, B4, e, G3).note(harp, A4, e).note(chime, B4, q, D4)
                .note(chime, C5, q, C4).note(chime, FS4, q, D4).note(chime, A4, q, D4)
                .chord(chime, G4, B4, q * 2, G3);
        middle.run();
        refrain.run();
        s.chord(bell, G4, D5, q * 2, G3);

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 8. We Wish You a Merry Christmas — Full Chorus + Good Tidings + Figgy Pudding + Finale
    // ------------------------------------------------------------------
    private static TuneData buildWeWishYou() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument chime = Instrument.CHIME;
        Instrument bell = Instrument.BELL;
        Instrument harp = Instrument.HARP;
        int q = 7;
        int e = 4;

        Runnable chorus = () -> {
            s.note(chime, D4, q);
            s.note(chime, G4, q, G3).note(chime, G4, e).note(chime, A4, e).note(chime, G4, e).note(chime, FS4, e);
            s.note(chime, E4, q, C4).note(chime, E4, q).note(chime, E4, q);
            s.note(chime, A4, q, A3).note(chime, A4, e).note(chime, B4, e).note(chime, A4, e).note(chime, G4, e);
            s.note(chime, FS4, q, D4).note(chime, D4, q).note(chime, D4, q);
            s.note(bell, B4, q, G3).note(bell, B4, e).note(bell, C5, e).note(bell, B4, e).note(bell, A4, e);
            s.note(bell, G4, q, E4).note(bell, E4, q).note(chime, D4, e).note(chime, D4, e);
            s.note(chime, E4, q, C4).note(chime, A4, q, D4).note(chime, FS4, q, D4);
            s.chord(bell, G4, B4, q * 2, G3);
        };

        Runnable tidings = () -> {
            s.note(harp, D4, q);
            s.note(bell, G4, q, G3).note(bell, G4, q).note(bell, G4, q);
            s.note(bell, FS4, q * 2, D4).note(bell, FS4, q);
            s.note(bell, G4, q, E4).note(bell, FS4, q).note(bell, E4, q);
            s.note(bell, D4, q * 2, D4).note(bell, A4, q);
            s.note(bell, B4, q, G3).note(bell, A4, q).note(bell, G4, q);
            s.note(bell, D5, q, D4).note(chime, D4, q).note(chime, D4, e).note(chime, D4, e);
            s.note(chime, E4, q, C4).note(chime, A4, q, D4).note(chime, FS4, q, D4);
            s.chord(bell, G4, D5, q * 2, G3);
        };

        chorus.run();
        tidings.run();
        // Second verse ("Now bring us some figgy pudding") + Good tidings + Grand Finale Chorus
        chorus.run();
        tidings.run();
        chorus.run();
        s.chord(bell, G4, D5, q * 2, G3);

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 9. Silent Night — Full Two Verses (Tender Bell/Harp -> Shimmering Celesta Finale)
    // ------------------------------------------------------------------
    private static TuneData buildSilentNight() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument bell = Instrument.BELL;
        Instrument chime = Instrument.CHIME;
        Instrument harp = Instrument.HARP;
        int e = 5;
        int q = 10;

        for (int verse = 0; verse < 2; verse++) {
            Instrument lead = (verse == 0) ? bell : chime;
            // Silent night, holy night
            s.chord(lead, G4, C4, q + e, C4).note(lead, A4, e).note(lead, G4, q);
            s.chord(lead, E4, C4, q * 3, C4);
            s.chord(lead, G4, C4, q + e, C4).note(lead, A4, e).note(lead, G4, q);
            s.chord(lead, E4, C4, q * 3, C4);

            // All is calm, all is bright
            s.chord(lead, D5, G4, q * 2, G3).note(lead, D5, q);
            s.chord(lead, B4, G4, q * 3, G3);
            s.chord(lead, C5, E4, q * 2, C4).note(lead, C5, q);
            s.chord(lead, G4, E4, q * 3, C4);

            // Round yon virgin, mother and child
            s.chord(harp, A4, F4, q * 2, F4).note(harp, A4, q);
            s.note(lead, C5, q + e, F4).note(lead, B4, e).note(lead, A4, q);
            s.note(lead, G4, q + e, C4).note(lead, A4, e).note(lead, G4, q);
            s.chord(lead, E4, C4, q * 3, C4);

            // Sleep in heavenly peace
            s.chord(lead, D5, G4, q * 2, G3).note(lead, D5, q);
            s.note(lead, F5, q + e, G3).note(lead, D5, e).note(lead, B4, q);
            s.chord(lead, C5, G4, q * 3, C4);
            s.chord(lead, E5, G4, q * 3, C4);
            s.note(lead, C5, q, C4).note(lead, G4, q).note(lead, E4, q);
            s.note(lead, G4, q + e, G3).note(lead, F4, e).note(lead, D4, q);
            s.chord(lead, C4, E4, q * 4, C4);
        }

        return s.finish(TRACK_GAP_TICKS);
    }

    // ------------------------------------------------------------------
    // 10. Deck the Halls — Full Two-Verse Festive Arrangement
    // ------------------------------------------------------------------
    private static TuneData buildDeckTheHalls() {
        ScoreBuilder s = new ScoreBuilder();
        Instrument chime = Instrument.CHIME;
        Instrument bell = Instrument.BELL;
        int q = 6;
        int e = 3;

        for (int verse = 0; verse < 2; verse++) {
            Instrument lead = (verse == 0) ? bell : chime;
            Instrument accent = (verse == 0) ? chime : bell;

            for (int repeat = 0; repeat < 2; repeat++) {
                s.note(lead, G4, q + e, C4).note(lead, F4, e).note(lead, E4, q, G3).note(lead, D4, q);
                s.note(lead, C4, q, C4).note(lead, D4, q).note(lead, E4, q, G3).note(lead, C4, q);
                s.note(accent, D4, e, G3).note(accent, E4, e).note(accent, F4, e).note(accent, D4, e)
                        .note(lead, E4, q + e, C4).note(lead, D4, e);
                s.note(lead, C4, q, G3).note(lead, B3, q).note(lead, C4, q * 2, C4);
            }

            s.note(accent, D4, q + e, G3).note(accent, E4, e).note(accent, F4, q, D4).note(accent, D4, q);
            s.note(accent, E4, q + e, C4).note(accent, F4, e).note(accent, G4, q, G3).note(accent, D4, q);
            s.note(accent, E4, e, C4).note(accent, FS4, e).note(accent, G4, q, G3)
                    .note(lead, A4, e, D4).note(lead, B4, e).note(lead, C5, q);
            s.note(lead, B4, q, G3).note(lead, A4, q, D4).note(lead, G4, q * 2, G3);

            s.note(lead, G4, q + e, C4).note(lead, F4, e).note(lead, E4, q, G3).note(lead, D4, q);
            s.note(lead, C4, q, C4).note(lead, D4, q).note(lead, E4, q, G3).note(lead, C4, q);
            s.note(accent, A4, e, F4).note(accent, A4, e).note(accent, A4, e).note(accent, A4, e)
                    .note(lead, G4, q + e, C4).note(lead, F4, e);
            s.note(lead, E4, q, G3).note(lead, D4, q).chord(lead, C4, G4, q * 2, C4);
        }

        return s.finish(TRACK_GAP_TICKS);
    }
}
