# Звіт про оптимізацію продуктивності запитів (Фаза 8)

**Згенеровано:** `2026-12-10 22:13:43 UTC`  
**СКБД:** PostgreSQL 16 (`EXPLAIN (ANALYZE, BUFFERS)`, медіана з 3 вимірів після 1 warm-up прогону)  
**Методика:** Етап «До» — без 9 вторинних індексів + `VACUUM ANALYZE`; Етап «Після» — із 9 індексами з `sql/08_indexes_optimization.sql` + `VACUUM ANALYZE`.

## Зведена таблиця порівняння «До / Після»

| Запит | Основне сканування (До) | Основне сканування (Після) | Час До, мс | Час Після, мс | Прискорення | Буфери До | Буфери Після | Зменшення I/O |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **Q04** | `Seq Scan (flight_turnaround), Seq Scan (service_order)` | `Index Scan (idx_service_order_active_turnaround on service_order)` | 3.459 | 1.814 | **1.91x** | 558 | 142 | **74.5%** |
| **Q08** | `Seq Scan (service_order), Seq Scan (crew_assignment)` | `Index Only Scan (idx_crew_assignment_started_at on crew_assignment)` | 5.324 | 3.764 | **1.41x** | 862 | 492 | **42.9%** |
| **Q11** | `Seq Scan (equipment_assignment), Seq Scan (equipment)` | `Index Only Scan (idx_equipment_assignment_from_equip on equipment_assignment)` | 1.406 | 0.493 | **2.85x** | 235 | 16 | **93.2%** |
| **Q16** | `Seq Scan (invoice_line), Seq Scan (invoice)` | `Index Only Scan (idx_invoice_line_invoice_id_cover on invoice_line)` | 2.875 | 0.415 | **6.93x** | 476 | 213 | **55.2%** |
| **Q03** | `Seq Scan (service_order), Seq Scan (flight_turnaround)` | `Index Scan (idx_flight_turnaround_sched_arr on flight_turnaround), Index Scan (idx_service_order_turnaround_id on service_order)` | 4.978 | 0.373 | **13.35x** | 557 | 65 | **88.3%** |

## Детальні плани виконання `EXPLAIN (ANALYZE, BUFFERS)`

### Q04: Оперативна черга активних і планових нарядів (10–13 грудня 2026)

- **Бізнес-правила:** БП-6
- **Прискорення:** `1.91x` (`3.459 мс` → `1.814 мс`)
- **Зменшення буферів:** `74.5%` (`558` → `142` блоків)

#### План ДО оптимізації
```text
Sort  (cost=1248.57..1248.72 rows=63 width=92) (actual time=3.190..3.209 rows=626 loops=1)
  Sort Key: so.planned_start, so.id
  Sort Method: quicksort  Memory: 100kB
  Buffers: shared hit=558
  ->  Hash Left Join  (cost=1041.77..1246.68 rows=63 width=92) (actual time=2.569..3.009 rows=626 loops=1)
        Hash Cond: (ft.stand_id = s.id)
        Buffers: shared hit=552
        ->  Hash Join  (cost=1040.10..1244.82 rows=63 width=96) (actual time=2.542..2.903 rows=626 loops=1)
              Hash Cond: (so.service_type_id = stype.id)
              Buffers: shared hit=551
              ->  Hash Join  (cost=1038.64..1243.17 rows=63 width=68) (actual time=2.515..2.800 rows=626 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=550
                    ->  Hash Join  (cost=1037.38..1241.68 rows=63 width=73) (actual time=2.487..2.702 rows=626 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=549
                          ->  Hash Join  (cost=1035.25..1239.38 rows=63 width=66) (actual time=2.457..2.597 rows=626 loops=1)
                                Hash Cond: (ft.id = so.turnaround_id)
                                Buffers: shared hit=548
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..151.00 rows=6000 width=36) (actual time=0.005..0.291 rows=6000 loops=1)
                                      Buffers: shared hit=91
                                ->  Hash  (cost=1034.46..1034.46 rows=63 width=46) (actual time=1.887..1.887 rows=626 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 58kB
                                      Buffers: shared hit=457
                                      ->  Seq Scan on service_order so  (cost=0.00..1034.46 rows=63 width=46) (actual time=1.541..1.796 rows=626 loops=1)
                                            Filter: ((planned_start >= '2026-12-10 00:00:00+00'::timestamp with time zone) AND (planned_start < '2026-12-13 00:00:00+00'::timestamp with time zone) AND ((status)::text = ANY ('{Planned,Assigned,InProgress}'::text[])))
                                            Rows Removed by Filter: 30172
                                            Buffers: shared hit=457
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.013..0.013 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.005 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.014..0.014 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.005..0.005 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.015..0.015 rows=20 loops=1)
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
  Buffers: shared hit=456
Planning Time: 2.497 ms
Execution Time: 3.392 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=224.20..224.36 rows=63 width=92) (actual time=1.551..1.571 rows=626 loops=1)
  Sort Key: so.planned_start, so.id
  Sort Method: quicksort  Memory: 100kB
  Buffers: shared hit=142
  ->  Hash Left Join  (cost=17.40..222.32 rows=63 width=92) (actual time=0.944..1.369 rows=626 loops=1)
        Hash Cond: (ft.stand_id = s.id)
        Buffers: shared hit=136
        ->  Hash Join  (cost=15.73..220.45 rows=63 width=96) (actual time=0.921..1.274 rows=626 loops=1)
              Hash Cond: (so.service_type_id = stype.id)
              Buffers: shared hit=135
              ->  Hash Join  (cost=14.28..218.81 rows=63 width=68) (actual time=0.890..1.170 rows=626 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=134
                    ->  Hash Join  (cost=13.01..217.31 rows=63 width=73) (actual time=0.868..1.076 rows=626 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=133
                          ->  Hash Join  (cost=10.88..215.01 rows=63 width=66) (actual time=0.840..0.975 rows=626 loops=1)
                                Hash Cond: (ft.id = so.turnaround_id)
                                Buffers: shared hit=132
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..151.00 rows=6000 width=36) (actual time=0.006..0.279 rows=6000 loops=1)
                                      Buffers: shared hit=91
                                ->  Hash  (cost=10.10..10.10 rows=63 width=46) (actual time=0.277..0.277 rows=626 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 58kB
                                      Buffers: shared hit=41
                                      ->  Index Scan using idx_service_order_active_turnaround on service_order so  (cost=0.28..10.10 rows=63 width=46) (actual time=0.014..0.185 rows=626 loops=1)
                                            Index Cond: ((planned_start >= '2026-12-10 00:00:00+00'::timestamp with time zone) AND (planned_start < '2026-12-13 00:00:00+00'::timestamp with time zone))
                                            Buffers: shared hit=41
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.014..0.014 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.004 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.010..0.010 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.004..0.005 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.017..0.018 rows=20 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 10kB
                    Buffers: shared hit=1
                    ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.004 rows=20 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.30..1.30 rows=30 width=12) (actual time=0.010..0.010 rows=30 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on stand s  (cost=0.00..1.30 rows=30 width=12) (actual time=0.001..0.003 rows=30 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=582
Planning Time: 3.316 ms
Execution Time: 1.806 ms
```

### Q08: Тижневий табель залучення перонних працівників (01–08 листопада 2026)

- **Бізнес-правила:** БП-8, БП-9
- **Прискорення:** `1.41x` (`5.324 мс` → `3.764 мс`)
- **Зменшення буферів:** `42.9%` (`862` → `492` блоків)

#### План ДО оптимізації
```text
Sort  (cost=1935.11..1935.31 rows=80 width=109) (actual time=5.120..5.124 rows=38 loops=1)
  Sort Key: (round(sum((EXTRACT(epoch FROM (ca.finished_at - ca.started_at)) / 3600.0)), 2)) DESC, (count(ca.service_order_id)) DESC, e.personnel_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=862
  ->  GroupAggregate  (cost=1927.24..1932.58 rows=80 width=109) (actual time=4.974..5.058 rows=38 loops=1)
        Group Key: e.id
        Buffers: shared hit=853
        ->  Sort  (cost=1927.24..1927.83 rows=237 width=93) (actual time=4.958..4.967 rows=246 loops=1)
              Sort Key: e.id
              Sort Method: quicksort  Memory: 55kB
              Buffers: shared hit=853
              ->  Hash Join  (cost=995.14..1917.89 rows=237 width=93) (actual time=4.351..4.901 rows=246 loops=1)
                    Hash Cond: (so.service_type_id = stype.id)
                    Buffers: shared hit=853
                    ->  Hash Join  (cost=993.69..1915.68 rows=237 width=101) (actual time=4.323..4.846 rows=246 loops=1)
                          Hash Cond: (ca.employee_id = e.id)
                          Buffers: shared hit=852
                          ->  Hash Join  (cost=989.89..1911.23 rows=237 width=40) (actual time=4.279..4.771 rows=246 loops=1)
                                Hash Cond: (so.id = ca.service_order_id)
                                Buffers: shared hit=850
                                ->  Seq Scan on service_order so  (cost=0.00..764.98 rows=30798 width=16) (actual time=0.004..1.464 rows=30798 loops=1)
                                      Buffers: shared hit=457
                                ->  Hash  (cost=986.92..986.92 rows=237 width=32) (actual time=1.646..1.647 rows=246 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 24kB
                                      Buffers: shared hit=393
                                      ->  Seq Scan on crew_assignment ca  (cost=0.00..986.92 rows=237 width=32) (actual time=1.370..1.607 rows=246 loops=1)
                                            Filter: ((started_at >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (started_at < '2026-11-08 00:00:00+00'::timestamp with time zone))
                                            Rows Removed by Filter: 39349
                                            Buffers: shared hit=393
                          ->  Hash  (cost=2.80..2.80 rows=80 width=69) (actual time=0.034..0.034 rows=80 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 17kB
                                Buffers: shared hit=2
                                ->  Seq Scan on employee e  (cost=0.00..2.80 rows=80 width=69) (actual time=0.007..0.018 rows=80 loops=1)
                                      Buffers: shared hit=2
                    ->  Hash  (cost=1.20..1.20 rows=20 width=8) (actual time=0.012..0.012 rows=20 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=8) (actual time=0.003..0.004 rows=20 loops=1)
                                Buffers: shared hit=1
Planning:
  Buffers: shared hit=348
Planning Time: 1.869 ms
Execution Time: 5.263 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=958.25..958.45 rows=80 width=109) (actual time=3.506..3.509 rows=38 loops=1)
  Sort Key: (round(sum((EXTRACT(epoch FROM (ca.finished_at - ca.started_at)) / 3600.0)), 2)) DESC, (count(ca.service_order_id)) DESC, e.personnel_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=492
  ->  HashAggregate  (cost=954.52..955.72 rows=80 width=109) (actual time=3.428..3.440 rows=38 loops=1)
        Group Key: e.id
        Batches: 1  Memory Usage: 48kB
        Buffers: shared hit=483
        ->  Nested Loop  (cost=20.07..950.90 rows=241 width=93) (actual time=2.729..3.335 rows=246 loops=1)
              Buffers: shared hit=483
              ->  Hash Join  (cost=19.92..941.97 rows=241 width=101) (actual time=2.715..3.254 rows=246 loops=1)
                    Hash Cond: (ca.employee_id = e.id)
                    Buffers: shared hit=464
                    ->  Hash Join  (cost=16.12..937.50 rows=241 width=40) (actual time=2.666..3.174 rows=246 loops=1)
                          Hash Cond: (so.id = ca.service_order_id)
                          Buffers: shared hit=462
                          ->  Seq Scan on service_order so  (cost=0.00..764.98 rows=30798 width=16) (actual time=0.004..1.423 rows=30798 loops=1)
                                Buffers: shared hit=457
                          ->  Hash  (cost=13.11..13.11 rows=241 width=32) (actual time=0.071..0.071 rows=246 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 24kB
                                Buffers: shared hit=5
                                ->  Index Only Scan using idx_crew_assignment_started_at on crew_assignment ca  (cost=0.29..13.11 rows=241 width=32) (actual time=0.022..0.042 rows=246 loops=1)
                                      Index Cond: ((started_at >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (started_at < '2026-11-08 00:00:00+00'::timestamp with time zone))
                                      Heap Fetches: 0
                                      Buffers: shared hit=5
                    ->  Hash  (cost=2.80..2.80 rows=80 width=69) (actual time=0.035..0.035 rows=80 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 17kB
                          Buffers: shared hit=2
                          ->  Seq Scan on employee e  (cost=0.00..2.80 rows=80 width=69) (actual time=0.008..0.018 rows=80 loops=1)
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
  Buffers: shared hit=469
Planning Time: 2.337 ms
Execution Time: 3.646 ms
```

### Q11: Завантаження спецтехніки GSE за два тижні листопада 2026

- **Бізнес-правила:** БП-10, БП-11
- **Прискорення:** `2.85x` (`1.406 мс` → `0.493 мс`)
- **Зменшення буферів:** `93.2%` (`235` → `16` блоків)

#### План ДО оптимізації
```text
Sort  (cost=608.89..609.65 rows=304 width=81) (actual time=1.224..1.228 rows=54 loops=1)
  Sort Key: (round(sum(ea.engine_hours_used), 2)) DESC, (count(ea.service_order_id)) DESC, eq.inventory_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=235
  ->  HashAggregate  (cost=591.79..596.35 rows=304 width=81) (actual time=1.146..1.161 rows=54 loops=1)
        Group Key: eq.id, et.name
        Batches: 1  Memory Usage: 61kB
        Buffers: shared hit=226
        ->  Hash Join  (cost=3.53..588.75 rows=304 width=54) (actual time=0.843..1.074 rows=308 loops=1)
              Hash Cond: (eq.equipment_type_id = et.id)
              Buffers: shared hit=226
              ->  Hash Join  (cost=2.35..586.35 rows=304 width=40) (actual time=0.819..1.016 rows=308 loops=1)
                    Hash Cond: (ea.equipment_id = eq.id)
                    Buffers: shared hit=225
                    ->  Seq Scan on equipment_assignment ea  (cost=0.00..583.14 rows=304 width=21) (actual time=0.786..0.944 rows=308 loops=1)
                          Filter: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamp with time zone))
                          Rows Removed by Filter: 23635
                          Buffers: shared hit=224
                    ->  Hash  (cost=1.60..1.60 rows=60 width=27) (actual time=0.016..0.018 rows=60 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 12kB
                          Buffers: shared hit=1
                          ->  Seq Scan on equipment eq  (cost=0.00..1.60 rows=60 width=27) (actual time=0.002..0.005 rows=60 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.08..1.08 rows=8 width=30) (actual time=0.011..0.011 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on equipment_type et  (cost=0.00..1.08 rows=8 width=30) (actual time=0.003..0.004 rows=8 loops=1)
                          Buffers: shared hit=1
Planning:
  Buffers: shared hit=295
Planning Time: 1.366 ms
Execution Time: 1.369 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=40.11..40.87 rows=304 width=81) (actual time=0.339..0.342 rows=54 loops=1)
  Sort Key: (round(sum(ea.engine_hours_used), 2)) DESC, (count(ea.service_order_id)) DESC, eq.inventory_number
  Sort Method: quicksort  Memory: 29kB
  Buffers: shared hit=16
  ->  HashAggregate  (cost=23.01..27.57 rows=304 width=81) (actual time=0.263..0.278 rows=54 loops=1)
        Group Key: eq.id, et.name
        Batches: 1  Memory Usage: 61kB
        Buffers: shared hit=7
        ->  Hash Join  (cost=3.82..19.97 rows=304 width=54) (actual time=0.091..0.190 rows=308 loops=1)
              Hash Cond: (eq.equipment_type_id = et.id)
              Buffers: shared hit=7
              ->  Hash Join  (cost=2.64..17.57 rows=304 width=40) (actual time=0.058..0.125 rows=308 loops=1)
                    Hash Cond: (ea.equipment_id = eq.id)
                    Buffers: shared hit=6
                    ->  Index Only Scan using idx_equipment_assignment_from_equip on equipment_assignment ea  (cost=0.29..14.37 rows=304 width=21) (actual time=0.026..0.059 rows=308 loops=1)
                          Index Cond: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamp with time zone) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamp with time zone))
                          Heap Fetches: 0
                          Buffers: shared hit=5
                    ->  Hash  (cost=1.60..1.60 rows=60 width=27) (actual time=0.018..0.018 rows=60 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 12kB
                          Buffers: shared hit=1
                          ->  Seq Scan on equipment eq  (cost=0.00..1.60 rows=60 width=27) (actual time=0.003..0.007 rows=60 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.08..1.08 rows=8 width=30) (actual time=0.012..0.012 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on equipment_type et  (cost=0.00..1.08 rows=8 width=30) (actual time=0.003..0.004 rows=8 loops=1)
                          Buffers: shared hit=1
Planning:
  Buffers: shared hit=336
Planning Time: 1.508 ms
Execution Time: 0.490 ms
```

### Q16: Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026

- **Бізнес-правила:** БП-16, БП-17, БП-18
- **Прискорення:** `6.93x` (`2.875 мс` → `0.415 мс`)
- **Зменшення буферів:** `55.2%` (`476` → `213` блоків)

#### План ДО оптимізації
```text
Sort  (cost=571.34..571.49 rows=58 width=102) (actual time=2.674..2.678 rows=64 loops=1)
  Sort Key: i.issue_date, i.invoice_number, il.service_order_id
  Sort Method: quicksort  Memory: 33kB
  Buffers: shared hit=476
  ->  Nested Loop  (cost=13.99..569.64 rows=58 width=102) (actual time=2.428..2.603 rows=64 loops=1)
        Buffers: shared hit=467
        ->  Nested Loop  (cost=13.85..565.20 rows=58 width=74) (actual time=2.415..2.561 rows=64 loops=1)
              Buffers: shared hit=435
              ->  Hash Join  (cost=13.56..542.02 rows=58 width=66) (actual time=2.394..2.473 rows=64 loops=1)
                    Hash Cond: (i.contract_id = hc.id)
                    Buffers: shared hit=243
                    ->  Hash Join  (cost=11.04..537.91 rows=347 width=55) (actual time=2.326..2.398 rows=353 loops=1)
                          Hash Cond: (il.invoice_id = i.id)
                          Buffers: shared hit=241
                          ->  Seq Scan on invoice_line il  (cost=0.00..465.88 rows=22988 width=30) (actual time=0.004..1.131 rows=22988 loops=1)
                                Buffers: shared hit=236
                          ->  Hash  (cost=10.97..10.97 rows=6 width=41) (actual time=0.025..0.025 rows=6 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                Buffers: shared hit=5
                                ->  Seq Scan on invoice i  (cost=0.00..10.97 rows=6 width=41) (actual time=0.019..0.020 rows=6 loops=1)
                                      Filter: ((issue_date >= '2026-10-01'::date) AND (issue_date <= '2026-10-31'::date))
                                      Rows Removed by Filter: 392
                                      Buffers: shared hit=5
                    ->  Hash  (cost=2.49..2.49 rows=2 width=27) (actual time=0.041..0.041 rows=2 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=2
                          ->  Hash Join  (cost=1.16..2.49 rows=2 width=27) (actual time=0.032..0.035 rows=2 loops=1)
                                Hash Cond: (hc.airline_id = al.id)
                                Buffers: shared hit=2
                                ->  Seq Scan on handling_contract hc  (cost=0.00..1.24 rows=24 width=32) (actual time=0.002..0.003 rows=24 loops=1)
                                      Buffers: shared hit=1
                                ->  Hash  (cost=1.15..1.15 rows=1 width=11) (actual time=0.015..0.015 rows=1 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                      Buffers: shared hit=1
                                      ->  Seq Scan on airline al  (cost=0.00..1.15 rows=1 width=11) (actual time=0.006..0.007 rows=1 loops=1)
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
Planning Time: 2.818 ms
Execution Time: 2.838 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=46.04..46.18 rows=58 width=102) (actual time=0.273..0.277 rows=64 loops=1)
  Sort Key: i.issue_date, i.invoice_number, il.service_order_id
  Sort Method: quicksort  Memory: 33kB
  Buffers: shared hit=213
  ->  Hash Join  (cost=3.19..44.34 rows=58 width=102) (actual time=0.115..0.204 rows=64 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=204
        ->  Nested Loop  (cost=1.74..42.71 rows=58 width=74) (actual time=0.083..0.164 rows=64 loops=1)
              Buffers: shared hit=203
              ->  Nested Loop  (cost=1.45..19.53 rows=58 width=66) (actual time=0.066..0.082 rows=64 loops=1)
                    Buffers: shared hit=11
                    ->  Nested Loop  (cost=1.16..13.64 rows=1 width=52) (actual time=0.052..0.055 rows=1 loops=1)
                          Join Filter: (i.contract_id = hc.id)
                          Rows Removed by Join Filter: 11
                          Buffers: shared hit=7
                          ->  Seq Scan on invoice i  (cost=0.00..10.97 rows=6 width=41) (actual time=0.019..0.020 rows=6 loops=1)
                                Filter: ((issue_date >= '2026-10-01'::date) AND (issue_date <= '2026-10-31'::date))
                                Rows Removed by Filter: 392
                                Buffers: shared hit=5
                          ->  Materialize  (cost=1.16..2.50 rows=2 width=27) (actual time=0.005..0.005 rows=2 loops=6)
                                Buffers: shared hit=2
                                ->  Hash Join  (cost=1.16..2.49 rows=2 width=27) (actual time=0.026..0.029 rows=2 loops=1)
                                      Hash Cond: (hc.airline_id = al.id)
                                      Buffers: shared hit=2
                                      ->  Seq Scan on handling_contract hc  (cost=0.00..1.24 rows=24 width=32) (actual time=0.001..0.002 rows=24 loops=1)
                                            Buffers: shared hit=1
                                      ->  Hash  (cost=1.15..1.15 rows=1 width=11) (actual time=0.010..0.010 rows=1 loops=1)
                                            Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                            Buffers: shared hit=1
                                            ->  Seq Scan on airline al  (cost=0.00..1.15 rows=1 width=11) (actual time=0.004..0.006 rows=1 loops=1)
                                                  Filter: ((iata_code)::text = 'LH'::text)
                                                  Rows Removed by Filter: 11
                                                  Buffers: shared hit=1
                    ->  Index Only Scan using idx_invoice_line_invoice_id_cover on invoice_line il  (cost=0.29..5.30 rows=58 width=30) (actual time=0.013..0.021 rows=64 loops=1)
                          Index Cond: (invoice_id = i.id)
                          Heap Fetches: 0
                          Buffers: shared hit=4
              ->  Index Scan using pk_service_order on service_order so  (cost=0.29..0.40 rows=1 width=16) (actual time=0.001..0.001 rows=1 loops=64)
                    Index Cond: (id = il.service_order_id)
                    Buffers: shared hit=192
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.018..0.018 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.004 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=534
Planning Time: 2.875 ms
Execution Time: 0.414 ms
```

### Q03: План і статус виконання нарядів по рейсах у 5-денному вікні

- **Бізнес-правила:** БП-4, БП-5, БП-6
- **Прискорення:** `13.35x` (`4.978 мс` → `0.373 мс`)
- **Зменшення буферів:** `88.3%` (`557` → `65` блоків)

#### План ДО оптимізації
```text
Sort  (cost=1121.69..1121.96 rows=108 width=102) (actual time=4.734..4.748 rows=84 loops=1)
  Sort Key: ft.scheduled_arrival, ft.id, so.id
  Sort Method: quicksort  Memory: 36kB
  Buffers: shared hit=557
  ->  Hash Join  (cost=201.13..1118.04 rows=108 width=102) (actual time=3.719..4.668 rows=84 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=551
        ->  Hash Join  (cost=199.68..1116.25 rows=108 width=74) (actual time=3.687..4.622 rows=84 loops=1)
              Hash Cond: (a.airline_id = al.id)
              Buffers: shared hit=550
              ->  Hash Join  (cost=198.41..1114.60 rows=108 width=79) (actual time=3.661..4.581 rows=84 loops=1)
                    Hash Cond: (ft.aircraft_id = a.id)
                    Buffers: shared hit=549
                    ->  Hash Join  (cost=196.29..1112.17 rows=108 width=72) (actual time=3.632..4.538 rows=84 loops=1)
                          Hash Cond: (so.turnaround_id = ft.id)
                          Buffers: shared hit=548
                          ->  Seq Scan on service_order so  (cost=0.00..841.98 rows=28134 width=38) (actual time=0.006..2.917 rows=28121 loops=1)
                                Filter: ((status)::text <> 'Cancelled'::text)
                                Rows Removed by Filter: 2677
                                Buffers: shared hit=457
                          ->  Hash  (cost=196.00..196.00 rows=23 width=42) (actual time=0.346..0.347 rows=17 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                Buffers: shared hit=91
                                ->  Seq Scan on flight_turnaround ft  (cost=0.00..196.00 rows=23 width=42) (actual time=0.281..0.339 rows=17 loops=1)
                                      Filter: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamp with time zone) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamp with time zone) AND ((status)::text <> 'Cancelled'::text))
                                      Rows Removed by Filter: 5983
                                      Buffers: shared hit=91
                    ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.013..0.014 rows=50 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 11kB
                          Buffers: shared hit=1
                          ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.004 rows=50 loops=1)
                                Buffers: shared hit=1
              ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.010..0.014 rows=12 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    Buffers: shared hit=1
                    ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.004..0.005 rows=12 loops=1)
                          Buffers: shared hit=1
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.017..0.018 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.004..0.005 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=360
Planning Time: 1.867 ms
Execution Time: 4.953 ms
```

#### План ПІСЛЯ оптимізації
```text
Sort  (cost=245.38..245.65 rows=108 width=102) (actual time=0.255..0.259 rows=84 loops=1)
  Sort Key: ft.scheduled_arrival, ft.id, so.id
  Sort Method: quicksort  Memory: 36kB
  Buffers: shared hit=65
  ->  Hash Join  (cost=5.42..241.73 rows=108 width=102) (actual time=0.128..0.190 rows=84 loops=1)
        Hash Cond: (so.service_type_id = stype.id)
        Buffers: shared hit=59
        ->  Nested Loop  (cost=3.96..239.94 rows=108 width=74) (actual time=0.100..0.152 rows=84 loops=1)
              Buffers: shared hit=58
              ->  Hash Join  (cost=3.68..49.11 rows=23 width=44) (actual time=0.087..0.102 rows=17 loops=1)
                    Hash Cond: (a.airline_id = al.id)
                    Buffers: shared hit=5
                    ->  Hash Join  (cost=2.41..47.76 rows=23 width=49) (actual time=0.061..0.069 rows=17 loops=1)
                          Hash Cond: (ft.aircraft_id = a.id)
                          Buffers: shared hit=4
                          ->  Index Scan using idx_flight_turnaround_sched_arr on flight_turnaround ft  (cost=0.28..45.57 rows=23 width=42) (actual time=0.029..0.033 rows=17 loops=1)
                                Index Cond: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamp with time zone) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamp with time zone))
                                Filter: ((status)::text <> 'Cancelled'::text)
                                Buffers: shared hit=3
                          ->  Hash  (cost=1.50..1.50 rows=50 width=23) (actual time=0.013..0.013 rows=50 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 11kB
                                Buffers: shared hit=1
                                ->  Seq Scan on aircraft a  (cost=0.00..1.50 rows=50 width=23) (actual time=0.001..0.005 rows=50 loops=1)
                                      Buffers: shared hit=1
                    ->  Hash  (cost=1.12..1.12 rows=12 width=11) (actual time=0.015..0.015 rows=12 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 9kB
                          Buffers: shared hit=1
                          ->  Seq Scan on airline al  (cost=0.00..1.12 rows=12 width=11) (actual time=0.008..0.009 rows=12 loops=1)
                                Buffers: shared hit=1
              ->  Index Scan using idx_service_order_turnaround_id on service_order so  (cost=0.29..8.25 rows=5 width=38) (actual time=0.002..0.002 rows=5 loops=17)
                    Index Cond: (turnaround_id = ft.id)
                    Filter: ((status)::text <> 'Cancelled'::text)
                    Rows Removed by Filter: 0
                    Buffers: shared hit=53
        ->  Hash  (cost=1.20..1.20 rows=20 width=44) (actual time=0.015..0.015 rows=20 loops=1)
              Buckets: 1024  Batches: 1  Memory Usage: 10kB
              Buffers: shared hit=1
              ->  Seq Scan on service_type stype  (cost=0.00..1.20 rows=20 width=44) (actual time=0.003..0.004 rows=20 loops=1)
                    Buffers: shared hit=1
Planning:
  Buffers: shared hit=500
Planning Time: 2.503 ms
Execution Time: 0.389 ms
```
