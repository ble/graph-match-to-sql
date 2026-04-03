FROM entities a
JOIN links r ON (
  a.label='User' AND
r.src_entity_id = a.entity_id)
JOIN entities b ON (
  b.label='Post' AND
b.entity_id = r.dst_entity_id)
