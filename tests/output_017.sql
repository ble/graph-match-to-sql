FROM entities a
JOIN links r ON (
  a.label='Product' AND
r.src_entity_id = a.entity_id)
JOIN entities b ON (
  b.label='Category' AND
b.entity_id = r.dst_entity_id)
WHERE a.price > 100 AND
b.active = true
