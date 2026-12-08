package org.geysermc.geyser.registry.mappings.components;

import com.google.gson.JsonElement;
import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinition;
import org.geysermc.geyser.item.exception.InvalidCustomMappingsFileException;
import org.geysermc.geyser.registry.mappings.components.readers.EquippableReader;

/**
 * Test-only dispatch seam for the one component used by this candidate. The
 * actual pinned EquippableReader and DataComponentReader implementations are
 * compiled and invoked; unsupported component keys fail closed.
 */
public final class DataComponentReaders {
    private DataComponentReaders() {
    }

    public static void readDataComponent(CustomItemDefinition.Builder builder, String key,
                                         JsonElement element, String baseContext)
        throws InvalidCustomMappingsFileException {
        if (!"minecraft:equippable".equals(key)) {
            throw new InvalidCustomMappingsFileException(
                "reading data components", "unsupported harness component " + key, baseContext);
        }
        DataComponentReader<?> reader = new EquippableReader();
        reader.read(builder, element, "component " + key, baseContext);
    }
}
