FROM entities a
JOIN links r ON (
  a.label='Team' AND
r.src_entity_id = a.entity_id)
JOIN entities b ON (
  b.label='Event' AND
b.entity_id = r.dst_entity_id)
JOIN links s ON (
  s.src_entity_id = b.entity_id)
JOIN entities c ON (
  c.label='Venue' AND
c.entity_id = s.dst_entity_id)
JOIN links t ON (
  t.src_entity_id = c.entity_id or t.dst_entity_id = c.entity_id)
JOIN entities d ON (
  d.label='City' AND
(d.entity_id = t.src_entity_id or d.entity_id = t.dst_entity_id))
