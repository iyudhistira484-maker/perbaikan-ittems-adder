package org.geysermc.mcprotocollib.protocol.data;

import com.google.gson.JsonElement;

/** Unused test seam: the candidate has no display_name fields. */
public final class DefaultComponentSerializer {
    private static final DefaultComponentSerializer INSTANCE = new DefaultComponentSerializer();

    private DefaultComponentSerializer() {
    }

    public static DefaultComponentSerializer get() {
        return INSTANCE;
    }

    public Object deserializeFromTree(JsonElement element) {
        throw new UnsupportedOperationException("display-name path is outside this parser harness");
    }
}
