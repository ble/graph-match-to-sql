FROM entities a
JOIN links r ON (
  a.label='Comment' AND
r.dst_entity_id = a.entity_id)
JOIN entities b ON (
  b.label='User' AND
b.entity_id = r.src_entity_id)
