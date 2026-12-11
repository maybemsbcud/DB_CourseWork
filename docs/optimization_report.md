# Звіт про оптимізацію продуктивності запитів (Фаза 8)

СКБД: PostgreSQL 16 (EXPLAIN (ANALYZE, BUFFERS), медіана з 3 вимірів після 1 warm-up прогону)  
Методика: Етап «До» – без 9 вторинних індексів + VACUUM ANALYZE; Етап «Після» – із 9 індексами з sql/08_indexes_optimization.sql + VACUUM ANALYZE.

## Зведена таблиця порівняння «До / Після»

| Запит | Основне сканування (До) | Основне сканування (Після) | Час До, мс | Час Після, мс | Прискорення | Буфери До | Буфери Після | Зменшення I/O |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Q04 | Seq Scan (flight_turnaround), Seq Scan (service_order) | Index Scan (idx_service_order_active_turnaround on service_order) | 3.681 | 1.782 | 2.07x | 558 | 142 | 74.5% |
| Q08 | Seq Scan (service_order), Seq Scan (crew_assignment) | Index Only Scan (idx_crew_assignment_started_at on crew_assignment) | 5.851 | 3.622 | 1.62x | 862 | 492 | 42.9% |
| Q11 | Seq Scan (equipment_assignment), Seq Scan (equipment) | Index Only Scan (idx_equipment_assignment_from_equip on equipment_assignment) | 1.352 | 0.498 | 2.71x | 235 | 16 | 93.2% |
| Q16 | Seq Scan (invoice_line), Seq Scan (invoice) | Index Only Scan (idx_invoice_line_invoice_id_cover on invoice_line) | 2.697 | 0.410 | 6.58x | 476 | 213 | 55.2% |
| Q03 | Seq Scan (service_order), Seq Scan (flight_turnaround) | Index Scan (idx_flight_turnaround_sched_arr on flight_turnaround), Index Scan (idx_service_order_turnaround_id on service_order) | 4.594 | 0.366 | 12.55x | 557 | 65 | 88.3% |

## Детальні плани виконання EXPLAIN (ANALYZE, BUFFERS)

### Q04: Оперативна черга активних і планових нарядів (10–13 грудня 2026)

- Бізнес-правила: БП-6
- Прискорення: 2.07x (3.681 мс → 1.782 мс)
- Зменшення буферів: 74.5% (558 → 142 блоків)

#### План ДО оптимізації
```text
Sort  (cost=1248.57..1248.72 rows=63 width=92) (actual time=3.179..3.199 rows=626 loops=1)
  Sort Key: so.planned_start, so.id
  Sort Method: quicksort  Memory: 100kB
  Buffers: shared hit=558
  ->  Hash Left Join  (cost=1041.77..1246.68 rows=63 width=92) (actual time=2.576..3.004 rows=626 loops=1)
        Hash Cond: (ft.stand_id = s.id)
        Buffers: shared hit=552
        ->  Hash Join  (cost=1040.10..1244.82 rows=63 width=96) (actual time=2.550..2.901 rows=626 loops=1)
              Hash Cond: (so.service_type_id = stype.id)
              Buffers: shared hit=551
              ->  Hash Join  (cost=1038.64..1243.17 rows=63 width=68) (actual time=2.525..2.800 rows=626 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=550
                    ->  Hash Join  (cost=1037.38..1241.68 rows=63 width=73) (actual time=2.503..2.707 rows=626 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=549
                          ->  Hash Join  (cost=1035.25..1239.38 rows=63 width=66) (actual time=2.474..2.602 rows=626 loops=1)
                                Hash Cond: (ft.id = so.turnaround_id)
                                Buffers: shared hit=548
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..151.00 rows=6000 width=36) (actual time=0.005..0.306 rows=6000 loops=1)
                                      Buffers: shared hit=91
                                ->  Hash  (cost=1034.46..1034.46 rows=63 width=46) (actual time=1.833..1.834 rows=626 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 58kB
                                      Buffers: shared hit=457
                                      ->  Seq Scan on service_order so  (cost=0.00..1034.46 rows=63 width=46) (actual time=1.498..1.741 rows=626 loops=1)
                                            Filter: ((planned_start >= '2026-12-10 00:00:00+00'::timestamp with time zone) AND (planned_start < '2026-12-13 00:00:00+00'::timestamp with time zone) AND ((status)::text = ANY ('{Planned,Assigned,InProgress}'::text[])))
                                            Rows Removed by Filter: 30172
                                            Buffers: shared hit=457
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.013..0.013 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.002..0.005 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.008..0.008 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.002..0.003 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.012..0.012 rows=20 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 10kB
                    Buffers: shared hit=1
                    ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.005 rows=20 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.30..1.30 rows=30 width=12) (actual time=0.011..0.011 rows=30 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on stand s  (cost=0.00..1.30 rows=30 width=12) (actual time=0.002..0.004 rows=30 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=459
Planning Time: 2.495 ms
Execution Time: 3.376 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=224.20..224.36 rows=63 width=92) (actual time=2.296..2.318 rows=626 loops=1)
  Sort Key: so.planned_start, so.id
  Sort Method: quicksort  Memory: 100kB
  Buffers: shared hit=142
  ->  Hash Left Join  (cost=17.40..222.32 rows=63 width=92) (actual time=1.665..2.113 rows=626 loops=1)
        Hash Cond: (ft.stand_id = s.id)
        Buffers: shared hit=136
        ->  Hash Join  (cost=15.73..220.45 rows=63 width=96) (actual time=1.623..1.996 rows=626 loops=1)
              Hash Cond: (so.service_type_id = stype.id)
              Buffers: shared hit=135
              ->  Hash Join  (cost=14.28..218.81 rows=63 width=68) (actual time=1.583..1.875 rows=626 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=134
                    ->  Hash Join  (cost=13.01..217.31 rows=63 width=73) (actual time=1.563..1.781 rows=626 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=133
                          ->  Hash Join  (cost=10.88..215.01 rows=63 width=66) (actual time=1.499..1.641 rows=626 loops=1)
                                Hash Cond: (ft.id = so.turnaround_id)
                                Buffers: shared hit=132
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..151.00 rows=6000 width=36) (actual time=0.013..0.528 rows=6000 loops=1)
                                      Buffers: shared hit=91
                                ->  Hash  (cost=10.10..10.10 rows=63 width=46) (actual time=0.395..0.396 rows=626 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 58kB
                                      Buffers: shared hit=41
                                      ->  Index Scan using idx_service_order_active_turnaround on service_order so  (cost=0.28..10.10 rows=63 width=46) (actual time=0.028..0.215 rows=626 loops=1)
                                            Index Cond: ((planned_start >= '2026-12-10 00:00:00+00'::timestamp with time zone) AND (planned_start < '2026-12-13 00:00:00+00'::timestamp with time zone))
                                            Buffers: shared hit=41
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.044..0.044 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.002..0.009 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.008..0.008 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.001..0.003 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.014..0.014 rows=20 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 10kB
                    Buffers: shared hit=1
                    ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.005 rows=20 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.30..1.30 rows=30 width=12) (actual time=0.020..0.020 rows=30 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on stand s  (cost=0.00..1.30 rows=30 width=12) (actual time=0.003..0.006 rows=30 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=585
Planning Time: 3.139 ms
Execution Time: 2.500 ms
```

### Q08: Тижневий табель залучення перонних працівників (01–08 листопада 2026)

- Бізнес-правила: БП-8, БП-9
- Прискорення: 1.62x (5.851 мс → 3.622 мс)
- Зменшення буферів: 42.9% (862 → 492 блоків)

#### План ДО оптимізації
```text
Sort  (cost=1934.56..1934.76 rows=80 width=109) (actual time=5.113..5.116 rows=38 loops=1)
  Sort Key: (round(sum((EXTRACT(epoch FROM (ca.finished_at - ca.started_at)) / 3600.0)), 2)) DESC, (count(ca.service_order_id)) DESC, e.personnel_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=862
  ->  GroupAggregate  (cost=1926.79..1932.03 rows=80 width=109) (actual time=4.964..5.046 rows=38 loops=1)
        Group Key: e.id
        Buffers: shared hit=853
        ->  Sort  (cost=1926.79..1927.37 rows=231 width=93) (actual time=4.951..4.960 rows=246 loops=1)
              Sort Key: e.id
              Sort Method: quicksort  Memory: 55kB
              Buffers: shared hit=853
              ->  Hash Join  (cost=995.06..1917.72 rows=231 width=93) (actual time=4.365..4.892 rows=246 loops=1)
                    Hash Cond: (so.service_type_id = stype.id)
                    Buffers: shared hit=853
                    ->  Hash Join  (cost=993.61..1915.53 rows=231 width=101) (actual time=4.340..4.841 rows=246 loops=1)
                          Hash Cond: (ca.employee_id = e.id)
                          Buffers: shared hit=852
                          ->  Hash Join  (cost=989.81..1911.09 rows=231 width=40) (actual time=4.303..4.775 rows=246 loops=1)
                                Hash Cond: (so.id = ca.service_order_id)
                                Buffers: shared hit=850
                                ->  Seq Scan on service_order so  (cost=0.00..764.98 rows=30798 width=16) (actual time=0.004..1.439 rows=30798 loops=1)
                                      Buffers: shared hit=457
                                ->  Hash  (cost=986.92..986.92 rows=231 width=32) (actual time=1.697..1.697 rows=246 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 24kB
                                      Buffers: shared hit=393
                                      ->  Seq Scan on crew_assignment ca  (cost=0.00..986.92 rows=231 width=32) (actual time=1.420..1.663 rows=246 loops=1)
                                            Filter: ((started_at >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (started_at < '2026-11-08 00:00:00+00'::timestamp with time zone))
                                            Rows Removed by Filter: 39349
                                            Buffers: shared hit=393
                          ->  Hash  (cost=2.80..2.80 rows=80 width=69) (actual time=0.024..0.025 rows=80 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 17kB
                                Buffers: shared hit=2
                                ->  Seq Scan on employee e  (cost=0.00..2.80 rows=80 width=69) (actual time=0.003..0.009 rows=80 loops=1)
                                      Buffers: shared hit=2
                    ->  Hash  (cost=1.20..1.20 rows=20 width=8) (actual time=0.012..0.012 rows=20 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=8) (actual time=0.003..0.004 rows=20 loops=1)
                                Buffers: shared hit=1
Planning:
  Buffers: shared hit=352
Planning Time: 1.744 ms
Execution Time: 5.251 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=957.82..958.02 rows=80 width=109) (actual time=3.437..3.441 rows=38 loops=1)
  Sort Key: (round(sum((EXTRACT(epoch FROM (ca.finished_at - ca.started_at)) / 3600.0)), 2)) DESC, (count(ca.service_order_id)) DESC, e.personnel_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=492
  ->  HashAggregate  (cost=954.09..955.29 rows=80 width=109) (actual time=3.366..3.378 rows=38 loops=1)
        Group Key: e.id
        Batches: 1  Memory Usage: 48kB
        Buffers: shared hit=483
        ->  Nested Loop  (cost=19.91..950.55 rows=236 width=93) (actual time=2.691..3.274 rows=246 loops=1)
              Buffers: shared hit=483
              ->  Hash Join  (cost=19.76..941.74 rows=236 width=101) (actual time=2.674..3.191 rows=246 loops=1)
                    Hash Cond: (ca.employee_id = e.id)
                    Buffers: shared hit=464
                    ->  Hash Join  (cost=15.96..937.29 rows=236 width=40) (actual time=2.631..3.110 rows=246 loops=1)
                          Hash Cond: (so.id = ca.service_order_id)
                          Buffers: shared hit=462
                          ->  Seq Scan on service_order so  (cost=0.00..764.98 rows=30798 width=16) (actual time=0.005..1.405 rows=30798 loops=1)
                                Buffers: shared hit=457
                          ->  Hash  (cost=13.01..13.01 rows=236 width=32) (actual time=0.072..0.072 rows=246 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 24kB
                                Buffers: shared hit=5
                                ->  Index Only Scan using idx_crew_assignment_started_at on crew_assignment ca  (cost=0.29..13.01 rows=236 width=32) (actual time=0.016..0.043 rows=246 loops=1)
                                      Index Cond: ((started_at >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (started_at < '2026-11-08 00:00:00+00'::timestamp with time zone))
                                      Heap Fetches: 0
                                      Buffers: shared hit=5
                    ->  Hash  (cost=2.80..2.80 rows=80 width=69) (actual time=0.028..0.028 rows=80 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 17kB
                          Buffers: shared hit=2
                          ->  Seq Scan on employee e  (cost=0.00..2.80 rows=80 width=69) (actual time=0.004..0.011 rows=80 loops=1)
                                Buffers: shared hit=2
              ->  Memoize  (cost=0.15..0.17 rows=1 width=8) (actual time=0.000..0.000 rows=1 loops=246)
                    Cache Key: so.service_type_id
                    Cache Mode: logical
                    Hits: 228  Misses: 18  Evictions: 0  Overflows: 0  Memory Usage: 2kB
                    Buffers: shared hit=19
                    ->  Index Only Scan using pk_service_type on service_type stype  (cost=0.14..0.16 rows=1 width=8) (actual time=0.001..0.001 rows=1 loops=18)
                          Index Cond: (id = so.service_type_id)
                          Heap Fetches: 0
                          Buffers: shared hit=19
Planning:
  Buffers: shared hit=473
Planning Time: 2.213 ms
Execution Time: 3.600 ms
```

### Q11: Завантаження спецтехніки GSE за два тижні листопада 2026

- Бізнес-правила: БП-10, БП-11
- Прискорення: 2.71x (1.352 мс → 0.498 мс)
- Зменшення буферів: 93.2% (235 → 16 блоків)

#### План ДО оптимізації
```text
Sort  (cost=608.89..609.65 rows=304 width=81) (actual time=1.249..1.253 rows=54 loops=1)
  Sort Key: (round(sum(ea.engine_hours_used), 2)) DESC, (count(ea.service_order_id)) DESC, eq.inventory_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=235
  ->  HashAggregate  (cost=591.79..596.35 rows=304 width=81) (actual time=1.169..1.184 rows=54 loops=1)
        Group Key: eq.id, et.name
        Batches: 1  Memory Usage: 61kB
        Buffers: shared hit=226
        ->  Hash Join  (cost=3.53..588.75 rows=304 width=54) (actual time=0.872..1.092 rows=308 loops=1)
              Hash Cond: (eq.equipment_type_id = et.id)
              Buffers: shared hit=226
              ->  Hash Join  (cost=2.35..586.35 rows=304 width=40) (actual time=0.849..1.036 rows=308 loops=1)
                    Hash Cond: (ea.equipment_id = eq.id)
                    Buffers: shared hit=225
                    ->  Seq Scan on equipment_assignment ea  (cost=0.00..583.14 rows=304 width=21) (actual time=0.814..0.961 rows=308 loops=1)
                          Filter: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamp with time zone))
                          Rows Removed by Filter: 23635
                          Buffers: shared hit=224
                    ->  Hash  (cost=1.60..1.60 rows=60 width=27) (actual time=0.021..0.023 rows=60 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 12kB
                          Buffers: shared hit=1
                          ->  Seq Scan on equipment eq  (cost=0.00..1.60 rows=60 width=27) (actual time=0.005..0.009 rows=60 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.08..1.08 rows=8 width=30) (actual time=0.010..0.010 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on equipment_type et  (cost=0.00..1.08 rows=8 width=30) (actual time=0.003..0.004 rows=8 loops=1)
                          Buffers: shared hit=1
Planning:
  Buffers: shared hit=297
Planning Time: 1.431 ms
Execution Time: 1.398 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=40.11..40.87 rows=304 width=81) (actual time=0.348..0.351 rows=54 loops=1)
  Sort Key: (round(sum(ea.engine_hours_used), 2)) DESC, (count(ea.service_order_id)) DESC, eq.inventory_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=16
  ->  HashAggregate  (cost=23.01..27.57 rows=304 width=81) (actual time=0.270..0.283 rows=54 loops=1)
        Group Key: eq.id, et.name
        Batches: 1  Memory Usage: 61kB
        Buffers: shared hit=7
        ->  Hash Join  (cost=3.82..19.97 rows=304 width=54) (actual time=0.083..0.191 rows=308 loops=1)
              Hash Cond: (eq.equipment_type_id = et.id)
              Buffers: shared hit=7
              ->  Hash Join  (cost=2.64..17.57 rows=304 width=40) (actual time=0.059..0.134 rows=308 loops=1)
                    Hash Cond: (ea.equipment_id = eq.id)
                    Buffers: shared hit=6
                    ->  Index Only Scan using idx_equipment_assignment_from_equip on equipment_assignment ea  (cost=0.29..14.37 rows=304 width=21) (actual time=0.024..0.062 rows=308 loops=1)
                          Index Cond: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamp with time zone))
                          Heap Fetches: 0
                          Buffers: shared hit=5
                    ->  Hash  (cost=1.60..1.60 rows=60 width=27) (actual time=0.020..0.020 rows=60 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 12kB
                          Buffers: shared hit=1
                          ->  Seq Scan on equipment eq  (cost=0.00..1.60 rows=60 width=27) (actual time=0.006..0.009 rows=60 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.08..1.08 rows=8 width=30) (actual time=0.010..0.011 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on equipment_type et  (cost=0.00..1.08 rows=8 width=30) (actual time=0.003..0.004 rows=8 loops=1)
                          Buffers: shared hit=1
Planning:
  Buffers: shared hit=338
Planning Time: 1.592 ms
Execution Time: 0.543 ms
```

### Q16: Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026

- Бізнес-правила: БП-16, БП-17, БП-18, БП-19
- Прискорення: 6.58x (2.697 мс → 0.410 мс)
- Зменшення буферів: 55.2% (476 → 213 блоків)

#### План ДО оптимізації
```text
Sort  (cost=571.34..571.49 rows=58 width=102) (actual time=2.553..2.557 rows=64 loops=1)
  Sort Key: i.issue_date, i.invoice_number, il.service_order_id
  Sort Method: quicksort  Memory: 33kB
  Buffers: shared hit=476
  ->  Nested Loop  (cost=13.99..569.64 rows=58 width=102) (actual time=2.303..2.479 rows=64 loops=1)
        Buffers: shared hit=467
        ->  Nested Loop  (cost=13.85..565.20 rows=58 width=74) (actual time=2.293..2.440 rows=64 loops=1)
              Buffers: shared hit=435
              ->  Hash Join  (cost=13.56..542.02 rows=58 width=66) (actual time=2.273..2.359 rows=64 loops=1)
                    Hash Cond: (i.contract_id = hc.id)
                    Buffers: shared hit=243
                    ->  Hash Join  (cost=11.04..537.91 rows=347 width=55) (actual time=2.212..2.285 rows=353 loops=1)
                          Hash Cond: (il.invoice_id = i.id)
                          Buffers: shared hit=241
                          ->  Seq Scan on invoice_line il  (cost=0.00..465.88 rows=22988 width=30) (actual time=0.001..1.051 rows=22988 loops=1)
                                Buffers: shared hit=236
                          ->  Hash  (cost=10.97..10.97 rows=6 width=41) (actual time=0.028..0.028 rows=6 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                Buffers: shared hit=5
                                ->  Seq Scan on invoice i  (cost=0.00..10.97 rows=6 width=41) (actual time=0.022..0.023 rows=6 loops=1)
                                      Filter: ((issue_date >= '2026-10-01'::date) AND (issue_date <= '2026-10-31'::date))
                                      Rows Removed by Filter: 392
                                      Buffers: shared hit=5
                    ->  Hash  (cost=2.49..2.49 rows=2 width=27) (actual time=0.034..0.034 rows=2 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=2
                          ->  Hash Join  (cost=1.16..2.49 rows=2 width=27) (actual time=0.025..0.028 rows=2 loops=1)
                                Hash Cond: (hc.airline_id = al.id)
                                Buffers: shared hit=2
                                ->  Seq Scan on handling_contract hc  (cost=0.00..1.24 rows=24 width=32) (actual time=0.002..0.003 rows=24 loops=1)
                                      Buffers: shared hit=1
                                ->  Hash  (cost=1.15..1.15 rows=1 width=11) (actual time=0.010..0.010 rows=1 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                      Buffers: shared hit=1
                                      ->  Seq Scan on airline al  (cost=0.00..1.15 rows=1 width=11) (actual time=0.003..0.004 rows=1 loops=1)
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
  Buffers: shared hit=423
Planning Time: 2.279 ms
Execution Time: 2.707 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=46.04..46.18 rows=58 width=102) (actual time=0.271..0.274 rows=64 loops=1)
  Sort Key: i.issue_date, i.invoice_number, il.service_order_id
  Sort Method: quicksort  Memory: 33kB
  Buffers: shared hit=213
  ->  Hash Join  (cost=3.19..44.34 rows=58 width=102) (actual time=0.110..0.197 rows=64 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=204
        ->  Nested Loop  (cost=1.74..42.71 rows=58 width=74) (actual time=0.083..0.161 rows=64 loops=1)
              Buffers: shared hit=203
              ->  Nested Loop  (cost=1.45..19.53 rows=58 width=66) (actual time=0.066..0.082 rows=64 loops=1)
                    Buffers: shared hit=11
                    ->  Nested Loop  (cost=1.16..13.64 rows=1 width=52) (actual time=0.049..0.052 rows=1 loops=1)
                          Join Filter: (i.contract_id = hc.id)
                          Rows Removed by Join Filter: 11
                          Buffers: shared hit=7
                          ->  Seq Scan on invoice i  (cost=0.00..10.97 rows=6 width=41) (actual time=0.016..0.017 rows=6 loops=1)
                                Filter: ((issue_date >= '2026-10-01'::date) AND (issue_date <= '2026-10-31'::date))
                                Rows Removed by Filter: 392
                                Buffers: shared hit=5
                          ->  Materialize  (cost=1.16..2.50 rows=2 width=27) (actual time=0.005..0.005 rows=2 loops=6)
                                Buffers: shared hit=2
                                ->  Hash Join  (cost=1.16..2.49 rows=2 width=27) (actual time=0.025..0.028 rows=2 loops=1)
                                      Hash Cond: (hc.airline_id = al.id)
                                      Buffers: shared hit=2
                                      ->  Seq Scan on handling_contract hc  (cost=0.00..1.24 rows=24 width=32) (actual time=0.001..0.002 rows=24 loops=1)
                                            Buffers: shared hit=1
                                      ->  Hash  (cost=1.15..1.15 rows=1 width=11) (actual time=0.008..0.008 rows=1 loops=1)
                                            Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                            Buffers: shared hit=1
                                            ->  Seq Scan on airline al  (cost=0.00..1.15 rows=1 width=11) (actual time=0.002..0.003 rows=1 loops=1)
                                                  Filter: ((iata_code)::text = 'LH'::text)
                                                  Rows Removed by Filter: 11
                                                  Buffers: shared hit=1
                    ->  Index Only Scan using idx_invoice_line_invoice_id_cover on invoice_line il  (cost=0.29..5.30 rows=58 width=30) (actual time=0.016..0.024 rows=64 loops=1)
                          Index Cond: (invoice_id = i.id)
                          Heap Fetches: 0
                          Buffers: shared hit=4
              ->  Index Scan using pk_service_order on service_order so  (cost=0.29..0.40 rows=1 width=16) (actual time=0.001..0.001 rows=1 loops=64)
                    Index Cond: (id = il.service_order_id)
                    Buffers: shared hit=192
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.012..0.013 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.005 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=534
Planning Time: 2.806 ms
Execution Time: 0.406 ms
```

### Q03: План і статус виконання нарядів по рейсах у 5-денному вікні

- Бізнес-правила: БП-4, БП-5, БП-6
- Прискорення: 12.55x (4.594 мс → 0.366 мс)
- Зменшення буферів: 88.3% (557 → 65 блоків)

#### План ДО оптимізації
```text
Sort  (cost=1121.64..1121.91 rows=108 width=102) (actual time=5.112..5.119 rows=84 loops=1)
  Sort Key: ft.scheduled_arrival, ft.id, so.id
  Sort Method: quicksort  Memory: 36kB
  Buffers: shared hit=557
  ->  Hash Join  (cost=201.13..1117.99 rows=108 width=102) (actual time=4.344..5.047 rows=84 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=551
        ->  Hash Join  (cost=199.68..1116.20 rows=108 width=74) (actual time=4.318..5.009 rows=84 loops=1)
              Hash Cond: (a.airline_id = al.id)
              Buffers: shared hit=550
              ->  Hash Join  (cost=198.41..1114.55 rows=108 width=79) (actual time=4.298..4.976 rows=84 loops=1)
                    Hash Cond: (ft.aircraft_id = a.id)
                    Buffers: shared hit=549
                    ->  Hash Join  (cost=196.29..1112.11 rows=108 width=72) (actual time=4.268..4.933 rows=84 loops=1)
                          Hash Cond: (so.turnaround_id = ft.id)
                          Buffers: shared hit=548
                          ->  Seq Scan on service_order so  (cost=0.00..841.98 rows=28113 width=38) (actual time=0.009..2.879 rows=28121 loops=1)
                                Filter: ((status)::text <> 'Cancelled'::text)
                                Rows Removed by Filter: 2677
                                Buffers: shared hit=457
                          ->  Hash  (cost=196.00..196.00 rows=23 width=42) (actual time=0.743..0.743 rows=17 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                Buffers: shared hit=91
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..196.00 rows=23 width=42) (actual time=0.577..0.719 rows=17 loops=1)
                                      Filter: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamp with time zone) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamp with time zone) AND ((status)::text <> 'Cancelled'::text))
                                      Rows Removed by Filter: 5983
                                      Buffers: shared hit=91
                    ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.012..0.013 rows=50 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 11kB
                          Buffers: shared hit=1
                          ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.004 rows=50 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.007..0.009 rows=12 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.002..0.002 rows=12 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.013..0.013 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.005 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=362
Planning Time: 2.335 ms
Execution Time: 5.263 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=245.38..245.65 rows=108 width=102) (actual time=0.236..0.240 rows=84 loops=1)
  Sort Key: ft.scheduled_arrival, ft.id, so.id
  Sort Method: quicksort  Memory: 36kB
  Buffers: shared hit=65
  ->  Hash Join  (cost=5.42..241.73 rows=108 width=102) (actual time=0.111..0.175 rows=84 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=59
        ->  Nested Loop  (cost=3.96..239.94 rows=108 width=74) (actual time=0.085..0.138 rows=84 loops=1)
              Buffers: shared hit=58
              ->  Hash Join  (cost=3.68..49.11 rows=23 width=44) (actual time=0.071..0.081 rows=17 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=5
                    ->  Hash Join  (cost=2.41..47.76 rows=23 width=49) (actual time=0.046..0.053 rows=17 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=4
                          ->  Index Scan using idx_flight_turnaround_sched_arr on flight_turnaround ft  (cost=0.28..45.57 rows=23 width=42) (actual time=0.018..0.023 rows=17 loops=1)
                                Index Cond: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamp with time zone) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamp with time zone))
                                Filter: ((status)::text <> 'Cancelled'::text)
                                Buffers: shared hit=3
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.013..0.013 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.002..0.005 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.014..0.014 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.005..0.006 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Index Scan using idx_service_order_turnaround_id on service_order so  (cost=0.29..8.25 rows=5 width=38) (actual time=0.002..0.003 rows=5 loops=17)
                    Index Cond: (turnaround_id = ft.id)
                    Filter: ((status)::text <> 'Cancelled'::text)
                    Rows Removed by Filter: 0
                    Buffers: shared hit=53
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.013..0.013 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.005 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=502
Planning Time: 2.560 ms
Execution Time: 0.367 ms
```
