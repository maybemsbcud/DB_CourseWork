# Звіт про оптимізацію продуктивності запитів (Фаза 8)

СКБД: PostgreSQL 16 (EXPLAIN (ANALYZE, BUFFERS), медіана з 3 вимірів після 1 warm-up прогону)  
Методика: Етап «До» – без 9 вторинних індексів + VACUUM ANALYZE; Етап «Після» – із 9 індексами з sql/08_indexes_optimization.sql + VACUUM ANALYZE.

## Зведена таблиця порівняння «До / Після»

| Запит | Основне сканування (До) | Основне сканування (Після) | Час До, мс | Час Після, мс | Прискорення | Буфери До | Буфери Після | Зменшення I/O |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Q04 | Seq Scan (flight_turnaround), Seq Scan (service_order) | Index Scan (idx_service_order_active_turnaround on service_order) | 3.388 | 1.697 | 2.00x | 558 | 142 | 74.5% |
| Q08 | Seq Scan (crew_assignment), Seq Scan (employee) | Index Only Scan (idx_crew_assignment_started_at on crew_assignment) | 1.957 | 0.404 | 4.84x | 404 | 16 | 96.0% |
| Q11 | Seq Scan (equipment_assignment), Seq Scan (equipment) | Index Only Scan (idx_equipment_assignment_from_equip on equipment_assignment) | 1.403 | 0.482 | 2.91x | 235 | 16 | 93.2% |
| Q16 | Seq Scan (invoice_line), Seq Scan (invoice) | Index Only Scan (idx_invoice_line_invoice_id_cover on invoice_line) | 2.648 | 0.420 | 6.30x | 476 | 213 | 55.2% |
| Q03 | Seq Scan (service_order), Seq Scan (flight_turnaround) | Index Scan (idx_flight_turnaround_sched_arr on flight_turnaround), Index Scan (idx_service_order_turnaround_id on service_order) | 4.750 | 0.383 | 12.40x | 557 | 65 | 88.3% |

## Детальні плани виконання EXPLAIN (ANALYZE, BUFFERS)

### Q04: Оперативна черга активних і планових нарядів (10–13 грудня 2026)

- Бізнес-правила: БП-6
- Прискорення: 2.00x (3.388 мс → 1.697 мс)
- Зменшення буферів: 74.5% (558 → 142 блоків)

#### План ДО оптимізації
```text
Sort  (cost=1248.64..1248.80 rows=64 width=92) (actual time=3.135..3.155 rows=626 loops=1)
  Sort Key: so.planned_start, so.id
  Sort Method: quicksort  Memory: 100kB
  Buffers: shared hit=558
  ->  Hash Left Join  (cost=1041.78..1246.72 rows=64 width=92) (actual time=2.540..2.968 rows=626 loops=1)
        Hash Cond: (ft.stand_id = s.id)
        Buffers: shared hit=552
        ->  Hash Join  (cost=1040.11..1244.85 rows=64 width=96) (actual time=2.514..2.867 rows=626 loops=1)
              Hash Cond: (so.service_type_id = stype.id)
              Buffers: shared hit=551
              ->  Hash Join  (cost=1038.66..1243.20 rows=64 width=68) (actual time=2.487..2.765 rows=626 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=550
                    ->  Hash Join  (cost=1037.39..1241.71 rows=64 width=73) (actual time=2.465..2.672 rows=626 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=549
                          ->  Hash Join  (cost=1035.26..1239.40 rows=64 width=66) (actual time=2.439..2.569 rows=626 loops=1)
                                Hash Cond: (ft.id = so.turnaround_id)
                                Buffers: shared hit=548
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..151.00 rows=6000 width=36) (actual time=0.005..0.301 rows=6000 loops=1)
                                      Buffers: shared hit=91
                                ->  Hash  (cost=1034.46..1034.46 rows=64 width=46) (actual time=1.870..1.871 rows=626 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 58kB
                                      Buffers: shared hit=457
                                      ->  Seq Scan on service_order so  (cost=0.00..1034.46 rows=64 width=46) (actual time=1.536..1.781 rows=626 loops=1)
                                            Filter: ((planned_start >= '2026-12-10 00:00:00+00'::timestamp with time zone) AND (planned_start < '2026-12-13 00:00:00+00'::timestamp with time zone) AND ((status)::text = ANY ('{Planned,Assigned,InProgress}'::text[])))
                                            Rows Removed by Filter: 30172
                                            Buffers: shared hit=457
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.012..0.013 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.004 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.009..0.009 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.002..0.003 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.012..0.012 rows=20 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 10kB
                    Buffers: shared hit=1
                    ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.002..0.004 rows=20 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.30..1.30 rows=30 width=12) (actual time=0.011..0.011 rows=30 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on stand s  (cost=0.00..1.30 rows=30 width=12) (actual time=0.002..0.004 rows=30 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=460
Planning Time: 2.517 ms
Execution Time: 3.335 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=224.20..224.36 rows=63 width=92) (actual time=1.500..1.520 rows=626 loops=1)
  Sort Key: so.planned_start, so.id
  Sort Method: quicksort  Memory: 100kB
  Buffers: shared hit=142
  ->  Hash Left Join  (cost=17.40..222.32 rows=63 width=92) (actual time=0.887..1.324 rows=626 loops=1)
        Hash Cond: (ft.stand_id = s.id)
        Buffers: shared hit=136
        ->  Hash Join  (cost=15.73..220.45 rows=63 width=96) (actual time=0.864..1.226 rows=626 loops=1)
              Hash Cond: (so.service_type_id = stype.id)
              Buffers: shared hit=135
              ->  Hash Join  (cost=14.28..218.81 rows=63 width=68) (actual time=0.838..1.124 rows=626 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=134
                    ->  Hash Join  (cost=13.01..217.31 rows=63 width=73) (actual time=0.816..1.026 rows=626 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=133
                          ->  Hash Join  (cost=10.88..215.01 rows=63 width=66) (actual time=0.790..0.927 rows=626 loops=1)
                                Hash Cond: (ft.id = so.turnaround_id)
                                Buffers: shared hit=132
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..151.00 rows=6000 width=36) (actual time=0.006..0.296 rows=6000 loops=1)
                                      Buffers: shared hit=91
                                ->  Hash  (cost=10.10..10.10 rows=63 width=46) (actual time=0.229..0.229 rows=626 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 58kB
                                      Buffers: shared hit=41
                                      ->  Index Scan using idx_service_order_active_turnaround on service_order so  (cost=0.28..10.10 rows=63 width=46) (actual time=0.016..0.137 rows=626 loops=1)
                                            Index Cond: ((planned_start >= '2026-12-10 00:00:00+00'::timestamp with time zone) AND (planned_start < '2026-12-13 00:00:00+00'::timestamp with time zone))
                                            Buffers: shared hit=41
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.014..0.014 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.004 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.007..0.007 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.002..0.002 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.013..0.013 rows=20 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 10kB
                    Buffers: shared hit=1
                    ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.004 rows=20 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.30..1.30 rows=30 width=12) (actual time=0.011..0.011 rows=30 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on stand s  (cost=0.00..1.30 rows=30 width=12) (actual time=0.002..0.004 rows=30 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=586
Planning Time: 3.162 ms
Execution Time: 1.700 ms
```

### Q08: Тижневий табель залучення перонних працівників (01–08 листопада 2026)

- Бізнес-правила: БП-8, БП-9
- Прискорення: 4.84x (1.957 мс → 0.404 мс)
- Зменшення буферів: 96.0% (404 → 16 блоків)

#### План ДО оптимізації
```text
Sort  (cost=999.09..999.29 rows=80 width=109) (actual time=1.902..1.905 rows=38 loops=1)
  Sort Key: (round(sum((EXTRACT(epoch FROM (ca.finished_at - ca.started_at)) / 3600.0)), 2)) DESC, (count(ca.service_order_id)) DESC, e.personnel_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=404
  ->  HashAggregate  (cost=995.36..996.56 rows=80 width=109) (actual time=1.766..1.778 rows=38 loops=1)
        Group Key: e.id
        Batches: 1  Memory Usage: 48kB
        Buffers: shared hit=395
        ->  Hash Join  (cost=3.80..991.44 rows=261 width=93) (actual time=1.399..1.679 rows=246 loops=1)
              Hash Cond: (ca.employee_id = e.id)
              Buffers: shared hit=395
              ->  Seq Scan on crew_assignment ca  (cost=0.00..986.92 rows=261 width=32) (actual time=1.347..1.595 rows=246 loops=1)
                    Filter: ((started_at >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (started_at < '2026-11-08 00:00:00+00'::timestamp with time zone))
                    Rows Removed by Filter: 39349
                    Buffers: shared hit=393
              ->  Hash  (cost=2.80..2.80 rows=80 width=69) (actual time=0.034..0.035 rows=80 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 17kB
                    Buffers: shared hit=2
                    ->  Seq Scan on employee e  (cost=0.00..2.80 rows=80 width=69) (actual time=0.007..0.017 rows=80 loops=1)
                          Buffers: shared hit=2
Planning:
  Buffers: shared hit=264
Planning Time: 1.442 ms
Execution Time: 2.076 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=24.88..25.08 rows=80 width=109) (actual time=0.297..0.299 rows=38 loops=1)
  Sort Key: (round(sum((EXTRACT(epoch FROM (ca.finished_at - ca.started_at)) / 3600.0)), 2)) DESC, (count(ca.service_order_id)) DESC, e.personnel_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=16
  ->  HashAggregate  (cost=21.15..22.35 rows=80 width=109) (actual time=0.221..0.232 rows=38 loops=1)
        Group Key: e.id
        Batches: 1  Memory Usage: 48kB
        Buffers: shared hit=7
        ->  Hash Join  (cost=4.09..17.55 rows=240 width=93) (actual time=0.076..0.135 rows=246 loops=1)
              Hash Cond: (ca.employee_id = e.id)
              Buffers: shared hit=7
              ->  Index Only Scan using idx_crew_assignment_started_at on crew_assignment ca  (cost=0.29..13.09 rows=240 width=32) (actual time=0.029..0.057 rows=246 loops=1)
                    Index Cond: ((started_at >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (started_at < '2026-11-08 00:00:00+00'::timestamp with time zone))
                    Heap Fetches: 0
                    Buffers: shared hit=5
              ->  Hash  (cost=2.80..2.80 rows=80 width=69) (actual time=0.034..0.034 rows=80 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 17kB
                    Buffers: shared hit=2
                    ->  Seq Scan on employee e  (cost=0.00..2.80 rows=80 width=69) (actual time=0.008..0.017 rows=80 loops=1)
                          Buffers: shared hit=2
Planning:
  Buffers: shared hit=305
Planning Time: 1.286 ms
Execution Time: 0.400 ms
```

### Q11: Завантаження спецтехніки GSE за два тижні листопада 2026

- Бізнес-правила: БП-10, БП-11
- Прискорення: 2.91x (1.403 мс → 0.482 мс)
- Зменшення буферів: 93.2% (235 → 16 блоків)

#### План ДО оптимізації
```text
Sort  (cost=608.89..609.65 rows=304 width=81) (actual time=1.187..1.191 rows=54 loops=1)
  Sort Key: (round(sum(ea.engine_hours_used), 2)) DESC, (count(ea.service_order_id)) DESC, eq.inventory_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=235
  ->  HashAggregate  (cost=591.79..596.35 rows=304 width=81) (actual time=1.112..1.127 rows=54 loops=1)
        Group Key: eq.id, et.name
        Batches: 1  Memory Usage: 61kB
        Buffers: shared hit=226
        ->  Hash Join  (cost=3.53..588.75 rows=304 width=54) (actual time=0.826..1.038 rows=308 loops=1)
              Hash Cond: (eq.equipment_type_id = et.id)
              Buffers: shared hit=226
              ->  Hash Join  (cost=2.35..586.35 rows=304 width=40) (actual time=0.801..0.981 rows=308 loops=1)
                    Hash Cond: (ea.equipment_id = eq.id)
                    Buffers: shared hit=225
                    ->  Seq Scan on equipment_assignment ea  (cost=0.00..583.14 rows=304 width=21) (actual time=0.770..0.911 rows=308 loops=1)
                          Filter: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamp with time zone))
                          Rows Removed by Filter: 23635
                          Buffers: shared hit=224
                    ->  Hash  (cost=1.60..1.60 rows=60 width=27) (actual time=0.019..0.020 rows=60 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 12kB
                          Buffers: shared hit=1
                          ->  Seq Scan on equipment eq  (cost=0.00..1.60 rows=60 width=27) (actual time=0.004..0.007 rows=60 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.08..1.08 rows=8 width=30) (actual time=0.010..0.010 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on equipment_type et  (cost=0.00..1.08 rows=8 width=30) (actual time=0.003..0.004 rows=8 loops=1)
                          Buffers: shared hit=1
Planning:
  Buffers: shared hit=290
Planning Time: 1.348 ms
Execution Time: 1.333 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=40.11..40.87 rows=304 width=81) (actual time=0.333..0.336 rows=54 loops=1)
  Sort Key: (round(sum(ea.engine_hours_used), 2)) DESC, (count(ea.service_order_id)) DESC, eq.inventory_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=16
  ->  HashAggregate  (cost=23.01..27.57 rows=304 width=81) (actual time=0.254..0.268 rows=54 loops=1)
        Group Key: eq.id, et.name
        Batches: 1  Memory Usage: 61kB
        Buffers: shared hit=7
        ->  Hash Join  (cost=3.82..19.97 rows=304 width=54) (actual time=0.082..0.180 rows=308 loops=1)
              Hash Cond: (eq.equipment_type_id = et.id)
              Buffers: shared hit=7
              ->  Hash Join  (cost=2.64..17.57 rows=304 width=40) (actual time=0.057..0.121 rows=308 loops=1)
                    Hash Cond: (ea.equipment_id = eq.id)
                    Buffers: shared hit=6
                    ->  Index Only Scan using idx_equipment_assignment_from_equip on equipment_assignment ea  (cost=0.29..14.37 rows=304 width=21) (actual time=0.021..0.048 rows=308 loops=1)
                          Index Cond: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamp with time zone))
                          Heap Fetches: 0
                          Buffers: shared hit=5
                    ->  Hash  (cost=1.60..1.60 rows=60 width=27) (actual time=0.019..0.020 rows=60 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 12kB
                          Buffers: shared hit=1
                          ->  Seq Scan on equipment eq  (cost=0.00..1.60 rows=60 width=27) (actual time=0.006..0.009 rows=60 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.08..1.08 rows=8 width=30) (actual time=0.010..0.010 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on equipment_type et  (cost=0.00..1.08 rows=8 width=30) (actual time=0.003..0.004 rows=8 loops=1)
                          Buffers: shared hit=1
Planning:
  Buffers: shared hit=331
Planning Time: 1.546 ms
Execution Time: 0.480 ms
```

### Q16: Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026

- Бізнес-правила: БП-16, БП-17, БП-18, БП-19
- Прискорення: 6.30x (2.648 мс → 0.420 мс)
- Зменшення буферів: 55.2% (476 → 213 блоків)

#### План ДО оптимізації
```text
Sort  (cost=571.34..571.49 rows=58 width=102) (actual time=2.624..2.628 rows=64 loops=1)
  Sort Key: i.issue_date, i.invoice_number, il.service_order_id
  Sort Method: quicksort  Memory: 33kB
  Buffers: shared hit=476
  ->  Nested Loop  (cost=13.99..569.64 rows=58 width=102) (actual time=2.371..2.551 rows=64 loops=1)
        Buffers: shared hit=467
        ->  Nested Loop  (cost=13.85..565.20 rows=58 width=74) (actual time=2.356..2.506 rows=64 loops=1)
              Buffers: shared hit=435
              ->  Hash Join  (cost=13.56..542.02 rows=58 width=66) (actual time=2.336..2.417 rows=64 loops=1)
                    Hash Cond: (i.contract_id = hc.id)
                    Buffers: shared hit=243
                    ->  Hash Join  (cost=11.04..537.91 rows=347 width=55) (actual time=2.268..2.346 rows=353 loops=1)
                          Hash Cond: (il.invoice_id = i.id)
                          Buffers: shared hit=241
                          ->  Seq Scan on invoice_line il  (cost=0.00..465.88 rows=22988 width=30) (actual time=0.004..1.039 rows=22988 loops=1)
                                Buffers: shared hit=236
                          ->  Hash  (cost=10.97..10.97 rows=6 width=41) (actual time=0.027..0.028 rows=6 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                Buffers: shared hit=5
                                ->  Seq Scan on invoice i  (cost=0.00..10.97 rows=6 width=41) (actual time=0.021..0.022 rows=6 loops=1)
                                      Filter: ((issue_date >= '2026-10-01'::date) AND (issue_date <= '2026-10-31'::date))
                                      Rows Removed by Filter: 392
                                      Buffers: shared hit=5
                    ->  Hash  (cost=2.49..2.49 rows=2 width=27) (actual time=0.035..0.035 rows=2 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=2
                          ->  Hash Join  (cost=1.16..2.49 rows=2 width=27) (actual time=0.026..0.029 rows=2 loops=1)
                                Hash Cond: (hc.airline_id = al.id)
                                Buffers: shared hit=2
                                ->  Seq Scan on handling_contract hc  (cost=0.00..1.24 rows=24 width=32) (actual time=0.002..0.003 rows=24 loops=1)
                                      Buffers: shared hit=1
                                ->  Hash  (cost=1.15..1.15 rows=1 width=11) (actual time=0.010..0.010 rows=1 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                      Buffers: shared hit=1
                                      ->  Seq Scan on airline al  (cost=0.00..1.15 rows=1 width=11) (actual time=0.004..0.005 rows=1 loops=1)
                                            Filter: ((iata_code)::text = 'LH'::text)
                                            Rows Removed by Filter: 11
                                            Buffers: shared hit=1
              ->  Index Scan using pk_service_order on service_order so  (cost=0.29..0.40 rows=1 width=16) (actual time=0.001..0.001 rows=1 loops=64)
                    Index Cond: (id = il.service_order_id)
                    Buffers: shared hit=192
        ->  Memoize  (cost=0.15..0.17 rows=1 width=44) (actual time=0.000..0.000 rows=1 loops=64)
              Cache Key: so.service_type_id
              Cache Mode: logical
              Hits: 48  Misses: 16  Evictions: 0  Overflows: 0  Memory Usage: 3kB
              Buffers: shared hit=32
              ->  Index Scan using pk_service_type on service_type stype  (cost=0.14..0.16 rows=1 width=44) (actual time=0.001..0.001 rows=1 loops=16)
                    Index Cond: (id = so.service_type_id)
                    Buffers: shared hit=32
Planning:
  Buffers: shared hit=424
Planning Time: 2.256 ms
Execution Time: 2.787 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=46.04..46.18 rows=58 width=102) (actual time=0.277..0.281 rows=64 loops=1)
  Sort Key: i.issue_date, i.invoice_number, il.service_order_id
  Sort Method: quicksort  Memory: 33kB
  Buffers: shared hit=213
  ->  Hash Join  (cost=3.19..44.34 rows=58 width=102) (actual time=0.117..0.206 rows=64 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=204
        ->  Nested Loop  (cost=1.74..42.71 rows=58 width=74) (actual time=0.089..0.168 rows=64 loops=1)
              Buffers: shared hit=203
              ->  Nested Loop  (cost=1.45..19.53 rows=58 width=66) (actual time=0.073..0.086 rows=64 loops=1)
                    Buffers: shared hit=11
                    ->  Nested Loop  (cost=1.16..13.64 rows=1 width=52) (actual time=0.055..0.058 rows=1 loops=1)
                          Join Filter: (i.contract_id = hc.id)
                          Rows Removed by Join Filter: 11
                          Buffers: shared hit=7
                          ->  Seq Scan on invoice i  (cost=0.00..10.97 rows=6 width=41) (actual time=0.020..0.021 rows=6 loops=1)
                                Filter: ((issue_date >= '2026-10-01'::date) AND (issue_date <= '2026-10-31'::date))
                                Rows Removed by Filter: 392
                                Buffers: shared hit=5
                          ->  Materialize  (cost=1.16..2.50 rows=2 width=27) (actual time=0.005..0.006 rows=2 loops=6)
                                Buffers: shared hit=2
                                ->  Hash Join  (cost=1.16..2.49 rows=2 width=27) (actual time=0.027..0.030 rows=2 loops=1)
                                      Hash Cond: (hc.airline_id = al.id)
                                      Buffers: shared hit=2
                                      ->  Seq Scan on handling_contract hc  (cost=0.00..1.24 rows=24 width=32) (actual time=0.001..0.002 rows=24 loops=1)
                                            Buffers: shared hit=1
                                      ->  Hash  (cost=1.15..1.15 rows=1 width=11) (actual time=0.008..0.008 rows=1 loops=1)
                                            Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                            Buffers: shared hit=1
                                            ->  Seq Scan on airline al  (cost=0.00..1.15 rows=1 width=11) (actual time=0.003..0.004 rows=1 loops=1)
                                                  Filter: ((iata_code)::text = 'LH'::text)
                                                  Rows Removed by Filter: 11
                                                  Buffers: shared hit=1
                    ->  Index Only Scan using idx_invoice_line_invoice_id_cover on invoice_line il  (cost=0.29..5.30 rows=58 width=30) (actual time=0.016..0.022 rows=64 loops=1)
                          Index Cond: (invoice_id = i.id)
                          Heap Fetches: 0
                          Buffers: shared hit=4
              ->  Index Scan using pk_service_order on service_order so  (cost=0.29..0.40 rows=1 width=16) (actual time=0.001..0.001 rows=1 loops=64)
                    Index Cond: (id = il.service_order_id)
                    Buffers: shared hit=192
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.012..0.012 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.004 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=535
Planning Time: 2.849 ms
Execution Time: 0.423 ms
```

### Q03: План і статус виконання нарядів по рейсах у 5-денному вікні

- Бізнес-правила: БП-4, БП-5, БП-6
- Прискорення: 12.40x (4.750 мс → 0.383 мс)
- Зменшення буферів: 88.3% (557 → 65 блоків)

#### План ДО оптимізації
```text
Sort  (cost=1121.67..1121.94 rows=108 width=102) (actual time=4.467..4.473 rows=84 loops=1)
  Sort Key: ft.scheduled_arrival, ft.id, so.id
  Sort Method: quicksort  Memory: 36kB
  Buffers: shared hit=557
  ->  Hash Join  (cost=201.13..1118.02 rows=108 width=102) (actual time=3.702..4.404 rows=84 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=551
        ->  Hash Join  (cost=199.68..1116.23 rows=108 width=74) (actual time=3.673..4.363 rows=84 loops=1)
              Hash Cond: (a.airline_id = al.id)
              Buffers: shared hit=550
              ->  Hash Join  (cost=198.41..1114.58 rows=108 width=79) (actual time=3.654..4.332 rows=84 loops=1)
                    Hash Cond: (ft.aircraft_id = a.id)
                    Buffers: shared hit=549
                    ->  Hash Join  (cost=196.29..1112.15 rows=108 width=72) (actual time=3.623..4.290 rows=84 loops=1)
                          Hash Cond: (so.turnaround_id = ft.id)
                          Buffers: shared hit=548
                          ->  Seq Scan on service_order so  (cost=0.00..841.98 rows=28125 width=38) (actual time=0.005..2.723 rows=28121 loops=1)
                                Filter: ((status)::text <> 'Cancelled'::text)
                                Rows Removed by Filter: 2677
                                Buffers: shared hit=457
                          ->  Hash  (cost=196.00..196.00 rows=23 width=42) (actual time=0.363..0.363 rows=17 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                Buffers: shared hit=91
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..196.00 rows=23 width=42) (actual time=0.290..0.356 rows=17 loops=1)
                                      Filter: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamp with time zone) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamp with time zone) AND ((status)::text <> 'Cancelled'::text))
                                      Rows Removed by Filter: 5983
                                      Buffers: shared hit=91
                    ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.015..0.016 rows=50 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 11kB
                          Buffers: shared hit=1
                          ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.004 rows=50 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.007..0.009 rows=12 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.001..0.002 rows=12 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.014..0.014 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.005 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=365
Planning Time: 1.939 ms
Execution Time: 4.617 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=245.38..245.65 rows=108 width=102) (actual time=0.231..0.235 rows=84 loops=1)
  Sort Key: ft.scheduled_arrival, ft.id, so.id
  Sort Method: quicksort  Memory: 36kB
  Buffers: shared hit=65
  ->  Hash Join  (cost=5.42..241.73 rows=108 width=102) (actual time=0.106..0.166 rows=84 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=59
        ->  Nested Loop  (cost=3.96..239.94 rows=108 width=74) (actual time=0.080..0.129 rows=84 loops=1)
              Buffers: shared hit=58
              ->  Hash Join  (cost=3.68..49.11 rows=23 width=44) (actual time=0.067..0.077 rows=17 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=5
                    ->  Hash Join  (cost=2.41..47.76 rows=23 width=49) (actual time=0.042..0.050 rows=17 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=4
                          ->  Index Scan using idx_flight_turnaround_sched_arr on flight_turnaround ft  (cost=0.28..45.57 rows=23 width=42) (actual time=0.014..0.018 rows=17 loops=1)
                                Index Cond: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamp with time zone) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamp with time zone))
                                Filter: ((status)::text <> 'Cancelled'::text)
                                Buffers: shared hit=3
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.013..0.014 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.002..0.005 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.013..0.014 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.008..0.009 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Index Scan using idx_service_order_turnaround_id on service_order so  (cost=0.29..8.25 rows=5 width=38) (actual time=0.002..0.002 rows=5 loops=17)
                    Index Cond: (turnaround_id = ft.id)
                    Filter: ((status)::text <> 'Cancelled'::text)
                    Rows Removed by Filter: 0
                    Buffers: shared hit=53
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.012..0.012 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.004 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=505
Planning Time: 3.291 ms
Execution Time: 0.368 ms
```
