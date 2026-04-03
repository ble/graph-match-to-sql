FROM entities a
JOIN links r ON (
  a.label='User' AND
  r.src_entity_id = a.entity_id AND
  r.label='CREATED')
JOIN entities b ON (
  b.label='Post' AND
  b.entity_id = r.dst_entity_id)
JOIN links s ON (
  s.src_entity_id = a.entity_id AND
  s.label='FOLLOWS')
JOIN entities c ON (
  c.label='User' AND
  c.entity_id = s.dst_entity_id)
