FROM entities a
JOIN links r ON (
  (r.src_entity_id = a.entity_id or r.dst_entity_id = a.entity_id) AND
a.label='Person')
JOIN entities b ON (
  (b.entity_id = r.src_entity_id or b.entity_id = r.dst_entity_id) AND
b.label='Person')
