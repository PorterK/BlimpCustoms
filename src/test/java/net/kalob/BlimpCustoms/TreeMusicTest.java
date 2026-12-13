package net.kalob.BlimpCustoms;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TreeMusicTest {

    @Test
    void allChristmasTunesHaveValidNoteBlockRangesAndTiming() {
        assertEquals(10, TreeMusic.Tune.values().length);
        assertEquals("Jingle Bell Rock", TreeMusic.Tune.JINGLE_BELL_ROCK.title());
        assertEquals("Rudolph the Red-Nosed Reindeer", TreeMusic.Tune.RUDOLPH.title());
        assertEquals("Have a Holly Jolly Christmas", TreeMusic.Tune.HOLLY_JOLLY.title());
        assertEquals("White Christmas", TreeMusic.Tune.WHITE_CHRISTMAS.title());
        assertEquals("Frosty the Snowman", TreeMusic.Tune.FROSTY.title());
        assertEquals("O Christmas Tree", TreeMusic.Tune.O_CHRISTMAS_TREE.title());
        for (TreeMusic.Tune tune : TreeMusic.Tune.values()) {
            assertFalse(tune.title().isBlank(), "blank title for " + tune);
            assertFalse(tune.notes().isEmpty(), "no notes in " + tune);
            assertTrue(tune.lengthTicks() >= 750, "expected full-form track (>=37.5s): " + tune + " was " + tune.lengthTicks());

            for (TreeMusic.NoteEvent note : tune.notes()) {
                assertTrue(note.tick() >= 0 && note.tick() < tune.lengthTicks(),
                        tune + " note tick out of bounds: " + note.tick());
                assertTrue(note.semitone() >= 0 && note.semitone() <= 24,
                        tune + " semitone out of Minecraft range: " + note.semitone());
                assertNotNull(note.instrument());
                float pitch = TreeMusic.semitoneToPitch(note.semitone());
                assertTrue(pitch >= 0.499f && pitch <= 2.001f,
                        tune + " pitch out of range: " + pitch);
            }
        }
    }

    @Test
    void semitonePitchMathMatchesMinecraftNoteBlocks() {
        assertEquals(0.5f, TreeMusic.semitoneToPitch(0), 1e-4f);
        assertEquals(1.0f, TreeMusic.semitoneToPitch(12), 1e-4f);
        assertEquals(2.0f, TreeMusic.semitoneToPitch(24), 1e-4f);
    }

    @Test
    void shuffleBagContainsEveryTuneOnceAndAvoidsBackToBackRepeat() {
        var rng = new java.util.Random(12345);
        for (TreeMusic.Tune previous : TreeMusic.Tune.values()) {
            var order = TreeMusic.shuffledOrder(rng, previous);
            assertEquals(TreeMusic.Tune.values().length, order.size());
            assertEquals(TreeMusic.Tune.values().length, new java.util.HashSet<>(order).size());
            assertNotEquals(previous, order.getFirst(), "shuffle repeated last-played tune back-to-back");
        }
    }
}
