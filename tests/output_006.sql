FROM entities a
JOIN links r ON (
  a.label='Author' AND
r.src_entity_id = a.entity_id)
JOIN entities b ON (
  b.label='Book' AND
b.entity_id = r.dst_entity_id)
JOIN links s ON (
  s.dst_entity_id = b.entity_id)
JOIN entities c ON (
  c.label='Reader' AND
c.entity_id = s.src_entity_id)
