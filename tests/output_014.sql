FROM entities a
JOIN links r ON (
  a.label='User' AND
r.src_entity_id = a.entity_id AND
r.since = 2020)
JOIN entities b ON (
  b.label='Group' AND
b.entity_id = r.dst_entity_id)
