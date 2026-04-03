FROM entities a
JOIN links r ON (
  a.label='Person' AND
(a.entity_id = r.src_entity_id or a.entity_id = r.dst_entity_id))
JOIN entities b ON (
  b.label='City' AND
(b.entity_id = r.src_entity_id or b.entity_id = r.dst_entity_id))
WHERE a.name = 'Bob'
