package com.google.common.collect;

import java.util.Collection;
import java.util.Map;

/** Minimal test-only surface used by the extracted upstream validation methods. */
public interface Multimap<K, V> {
    Collection<Map.Entry<K, V>> entries();
    Collection<V> get(K key);
}
