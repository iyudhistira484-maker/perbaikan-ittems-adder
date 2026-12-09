package org.geysermc.geyser;

import java.util.ArrayList;
import java.util.List;

/** Test-only logger boundary used by ItemMappingsReader_v2's error branches. */
public final class GeyserImpl {
    private static final List<String> ERRORS = new ArrayList<>();
    private static final List<String> WARNINGS = new ArrayList<>();
    private static final GeyserImpl INSTANCE = new GeyserImpl();
    private static final TestLogger LOGGER = new TestLogger();

    private GeyserImpl() {
    }

    public static GeyserImpl getInstance() {
        return INSTANCE;
    }

    public TestLogger getLogger() {
        return LOGGER;
    }

    public static List<String> errors() {
        return List.copyOf(ERRORS);
    }

    public static List<String> warnings() {
        return List.copyOf(WARNINGS);
    }

    public static final class TestLogger {
        public void error(String message) {
            ERRORS.add(message);
        }

        public void error(String message, Throwable error) {
            ERRORS.add(message + " :: " + error.getClass().getName() + ": " + error.getMessage());
        }

        public void warning(String message) {
            WARNINGS.add(message);
        }
    }
}
