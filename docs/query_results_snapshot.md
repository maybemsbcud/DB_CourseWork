# Знімок результатів запитів, функцій, представлень та процедур (Фаза 9)

**Згенеровано:** `2026-12-10 22:11:47 UTC`  
**БД:** `airport_ground_handling` (`PostgreSQL 16`)  
**Примітка:** У таблицях показано перші до 10 рядків; `row_count` відображає точну кількість рядків результату. Виклики процедур виконано в атомарній транзакції з `ROLLBACK` без зміни еталонних 126 534 рядків.

---

## 1. Аналітичні запити `Q01`–`Q22` (`sql/07_queries.sql`)

| Код | Призначення | Бізнес-правила | `row_count` |
|---|---|---|---:|
| **Q01** | Реєстр активних договорів SGHA та флоту авіакомпаній | БП-1, БП-2 | 12 |
| **Q02** | Завантаженість місць стоянок за терміналами та типами | БП-3, БП-4 | 30 |
| **Q03** | План і статус виконання нарядів по рейсах у 5-денному вікні | БП-4, БП-5, БП-6 | 84 |
| **Q04** | Оперативна черга активних і планових нарядів (10–13 грудня 2026) | БП-6 | 626 |
| **Q05** | Борти з перевищенням планового розвороту та зафіксованими затримками | БП-5, БП-14 | 47 |
| **Q06** | Агрегований пул виконаних, але ще не білінгованих нарядів | БП-17, БП-18 | 206 |
| **Q07** | Працівники з навантаженням вище середнього за посадою | БП-7, БП-8, БП-9 | 18 |
| **Q08** | Тижневий табель залучення перонних працівників (01–08 листопада 2026) | БП-8, БП-9 | 38 |
| **Q09** | Напрацювання спецтехніки GSE у порівнянні із середнім по типу | БП-10, БП-11 | 54 |
| **Q10** | Рейтинг авіакомпаній за перевищенням норми часу розвороту | БП-5 | 12 |
| **Q11** | Завантаження спецтехніки GSE за два тижні листопада 2026 | БП-10, БП-11 | 54 |
| **Q12** | Інспектори, що виконували повірку спецтехніки підвищеної небезпеки | БП-7, БП-8, БП-12 | 12 |
| **Q13** | Послуги для широкофюзеляжних ПС E із тарифом вище всіх послуг Cabin & Catering | БП-13 | 3 |
| **Q14** | Топ-3 найдохідніші послуги в кожній категорії за 2024–2026 роки | БП-6, БП-17 | 16 |
| **Q15** | Аудит повірок і виявлення проблемної спецтехніки GSE | БП-10, БП-12 | 6 |
| **Q16** | Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026 | БП-16, БП-17, БП-18 | 64 |
| **Q17** | Помісячна виручка аеропорту з наростаючим підсумком (2024–2026) | БП-2, БП-16 | 34 |
| **Q18** | Рейтинг авіакомпаній за затримками з вини хендлера (GroundHandler) | БП-14, БП-15 | 12 |
| **Q19** | Вплив видів наземних нарядів на затримки рейсів | БП-14, БП-15 | 46 |
| **Q20** | Фінансовий аудит дебіторських рахунків (Issued/Overdue) та звірка сум | БП-16, БП-17 | 30 |
| **Q21** | Динаміка тарифної сітки 2024–2026 для середньомагістральних ПС (C) | БП-13 | 60 |
| **Q22** | Верифікація ієрархії перонних допусків бригад і спецтехніки | БП-8, БП-10 | 50 |

### Q01: Реєстр активних договорів SGHA та флоту авіакомпаній

- **Бізнес-правила:** БП-1, БП-2
- **Опис:** Перелік активних у 2026 році договорів наземного обслуговування із кількістю бортів у флоті перевізника та залишком днів дії контракту.
- **Кількість рядків (`row_count`):** `12`

| iata_code | icao_code | airline_name | country | contract_number | valid_from | valid_to | days_remaining | payment_terms_days | total_aircraft | active_aircraft |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AF | AFR | Air France | France | SGHA-2026-01019 | 2026-01-01 | 2027-12-31 | 386 | 30 | 4 | 4 |
| CV | CLX | Cargolux Airlines | Luxembourg | SGHA-2026-01024 | 2026-01-01 | 2027-12-31 | 386 | 15 | 4 | 3 |
| EK | UAE | Emirates | UAE | SGHA-2026-01023 | 2026-01-01 | 2027-12-31 | 386 | 45 | 4 | 4 |
| FR | RYR | Ryanair | Ireland | SGHA-2026-01017 | 2026-01-01 | 2027-12-31 | 386 | 45 | 4 | 4 |
| KL | KLM | KLM Royal Dutch Airlines | Netherlands | SGHA-2026-01020 | 2026-01-01 | 2027-12-31 | 386 | 45 | 4 | 4 |
| LH | DLH | Lufthansa | Germany | SGHA-2026-01014 | 2026-01-01 | 2027-12-31 | 386 | 45 | 5 | 4 |
| LO | LOT | LOT Polish Airlines | Poland | SGHA-2026-01015 | 2026-01-01 | 2027-12-31 | 386 | 15 | 4 | 4 |
| OS | AUA | Austrian Airlines | Austria | SGHA-2026-01021 | 2026-01-01 | 2027-12-31 | 386 | 15 | 4 | 4 |
| PS | AUI | Ukraine International Airlines | Ukraine | SGHA-2026-01013 | 2026-01-01 | 2027-12-31 | 386 | 30 | 5 | 4 |
| QR | QTR | Qatar Airways | Qatar | SGHA-2026-01022 | 2026-01-01 | 2027-12-31 | 386 | 30 | 4 | 4 |

### Q02: Завантаженість місць стоянок за терміналами та типами

- **Бізнес-правила:** БП-3, БП-4
- **Опис:** Статистика обслуговування візитів ПС по кожній стоянці з розподілом на завершені, активні/заплановані та скасовані розвороти.
- **Кількість рядків (`row_count`):** `30`

| terminal_code | stand_type_name | stand_number | max_wingspan_category | stand_status | total_turnarounds | departed_count | active_or_planned_count | cancelled_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CARGO | Cargo | C02 | F | Available | 551 | 416 | 125 | 10 |
| CARGO | Cargo | C01 | F | Available | 503 | 376 | 122 | 5 |
| CARGO | Cargo | C03 | E | Available | 311 | 227 | 79 | 5 |
| CARGO | Cargo | C04 | D | Available | 184 | 148 | 35 | 1 |
| T1 | Contact (Jetbridge) | 105 | D | Available | 190 | 134 | 51 | 5 |
| T1 | Contact (Jetbridge) | 106 | D | Available | 172 | 124 | 46 | 2 |
| T1 | Remote | 110R | C | Available | 151 | 115 | 35 | 1 |
| T1 | Contact (Jetbridge) | 101 | C | Available | 146 | 110 | 34 | 2 |
| T1 | Contact (Jetbridge) | 104 | C | Available | 142 | 106 | 34 | 2 |
| T1 | De-icing Pad | DEI-1 | C | Available | 127 | 96 | 28 | 3 |

### Q03: План і статус виконання нарядів по рейсах у 5-денному вікні

- **Бізнес-правила:** БП-4, БП-5, БП-6
- **Опис:** Оперативна вибірка нескасованих нарядів на обслуговування візитів ПС у вікні 10–15 жовтня 2026 року (Benchmark #5).
- **Кількість рядків (`row_count`):** `84`

| turnaround_id | scheduled_arrival | flight_category | turnaround_status | airline_iata | registration_number | service_order_id | service_code | service_name | order_status | quantity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4963 | 2026-10-10 12:06:00+00 | Cargo | Departed | CV | LX-KGC | 25520 | STAIR-PAX | Passenger Boarding Stairs | Completed | 0.67 |
| 4963 | 2026-10-10 12:06:00+00 | Cargo | Departed | CV | LX-KGC | 25521 | PAX-BUS | Passenger Apron Transfer | Completed | 320.00 |
| 4963 | 2026-10-10 12:06:00+00 | Cargo | Departed | CV | LX-KGC | 25522 | FUEL-JET | Jet A-1 Refueling Service | Completed | 8.50 |
| 4963 | 2026-10-10 12:06:00+00 | Cargo | Departed | CV | LX-KGC | 25523 | LAV-SRV | Lavatory Servicing | Completed | 1.00 |
| 4963 | 2026-10-10 12:06:00+00 | Cargo | Departed | CV | LX-KGC | 25524 | PUSH-01 | Aircraft Pushback & Towing | Completed | 1.00 |
| 4964 | 2026-10-10 19:00:00+00 | Scheduled | Completed | AF | FG-FDB | 25526 | LAV-SRV | Lavatory Servicing | Completed | 1.00 |
| 4964 | 2026-10-10 19:00:00+00 | Scheduled | Completed | AF | FG-FDB | 25527 | GPU-PWR | Ground Power Unit 400Hz | Completed | 0.75 |
| 4964 | 2026-10-10 19:00:00+00 | Scheduled | Completed | AF | FG-FDB | 25528 | TECH-TRN | Transit Line Technical Check | Completed | 1.00 |
| 4964 | 2026-10-10 19:00:00+00 | Scheduled | Completed | AF | FG-FDB | 25529 | WATER-SRV | Potable Water Servicing | Completed | 331.54 |
| 4965 | 2026-10-11 14:51:00+00 | Scheduled | Completed | W6 | HA-WIU | 25530 | WATER-SRV | Potable Water Servicing | Completed | 265.03 |

### Q04: Оперативна черга активних і планових нарядів (10–13 грудня 2026)

- **Бізнес-правила:** БП-6
- **Опис:** Вузька селективна вибірка нарядів у статусах Planned, Assigned, InProgress на найближчі 72 години із прив'язкою до стоянки та борту (Benchmark #1).
- **Кількість рядків (`row_count`):** `626`

| service_order_id | planned_start | order_status | quantity | service_code | service_name | arrival_flight_number | departure_flight_number | airline_iata | registration_number | stand_number |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 27618 | 2026-12-10 00:07:00+00 | Planned | 0.75 | GPU-PWR | Ground Power Unit 400Hz | OS7313 | OS7314 | OS | OE-VXZ | 201 |
| 27619 | 2026-12-10 00:20:00+00 | Assigned | 1.00 | PUSH-01 | Aircraft Pushback & Towing | OS7313 | OS7314 | OS | OE-VXZ | 201 |
| 27624 | 2026-12-10 00:25:00+00 | Planned | 1.00 | TECH-TRN | Transit Line Technical Check | FR7316 | FR7317 | FR | EI-PJD | 106 |
| 27620 | 2026-12-10 00:33:00+00 | Planned | 66.00 | PAX-BUS | Passenger Apron Transfer | OS7313 | OS7314 | OS | OE-VXZ | 201 |
| 27625 | 2026-12-10 00:40:00+00 | Assigned | 519.71 | WATER-SRV | Potable Water Servicing | FR7316 | FR7317 | FR | EI-PJD | 106 |
| 27630 | 2026-12-10 00:41:00+00 | InProgress | 12.00 | CATER-ULD | Inflight Catering Uplift | CV7319 | CV7320 | CV | LX-KGC | 202 |
| 27621 | 2026-12-10 00:46:00+00 | Assigned | 407.35 | DEICE-T1 | De-icing Fluid Type I Application | OS7313 | OS7314 | OS | OE-VXZ | 201 |
| 27626 | 2026-12-10 00:55:00+00 | Planned | 0.67 | STAIR-PAX | Passenger Boarding Stairs | FR7316 | FR7317 | FR | EI-PJD | 106 |
| 27622 | 2026-12-10 00:59:00+00 | Planned | 1.00 | TECH-TRN | Transit Line Technical Check | OS7313 | OS7314 | OS | OE-VXZ | 201 |
| 27631 | 2026-12-10 01:03:00+00 | InProgress | 30.00 | ENG-WARM | Winter Engine Pre-heating | CV7319 | CV7320 | CV | LX-KGC | 202 |

### Q05: Борти з перевищенням планового розвороту та зафіксованими затримками

- **Бізнес-правила:** БП-5, БП-14
- **Опис:** Перелік повітряних суден, які мали фактичне перевищення планового вильоту за наявності хоча б одного інциденту затримки (підзапит EXISTS).
- **Кількість рядків (`row_count`):** `47`

| airline_iata | registration_number | aircraft_type_icao | delayed_turnarounds_count | avg_departure_overrun_min | max_overrun_interval |
| --- | --- | --- | --- | --- | --- |
| EK | A6-BLV | B738 | 39 | 9.1 | 00:20:00 |
| FR | EI-JVH | A359 | 39 | 8.4 | 00:19:00 |
| LO | SP-NNN | A359 | 38 | 8.8 | 00:19:00 |
| EK | A6-LRX | B763 | 37 | 8.2 | 00:19:00 |
| W6 | HA-SQO | A320 | 36 | 9.8 | 00:20:00 |
| KL | PH-YEK | B77W | 36 | 9.7 | 00:19:00 |
| LO | SP-TBJ | B738 | 36 | 8.1 | 00:18:00 |
| KL | PH-IKM | B748 | 36 | 7.9 | 00:19:00 |
| QR | A7-ESG | B748 | 35 | 8.9 | 00:19:00 |
| FR | EI-TBJ | C208 | 35 | 8.3 | 00:19:00 |

### Q06: Агрегований пул виконаних, але ще не білінгованих нарядів

- **Бізнес-правила:** БП-17, БП-18
- **Опис:** Виявлення нарядів у статусі Completed за жовтень–грудень 2026 року, які ще не включені до жодної позиції рахунку-фактури (підзапит NOT EXISTS).
- **Кількість рядків (`row_count`):** `206`

| airline_iata | airline_name | service_code | service_name | unbilled_orders_count | total_unbilled_quantity | earliest_service_date | latest_service_date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QR | Qatar Airways | ENG-WARM | Winter Engine Pre-heating | 27 | 801.00 | 2026-10-01 | 2026-12-19 |
| EK | Emirates | ENG-WARM | Winter Engine Pre-heating | 21 | 626.00 | 2026-10-04 | 2026-12-17 |
| QR | Qatar Airways | ANTIICE-4 | Anti-icing Fluid Type IV Protection | 21 | 7727.22 | 2026-10-04 | 2026-12-19 |
| EK | Emirates | GPU-PWR | Ground Power Unit 400Hz | 20 | 13.17 | 2026-10-04 | 2026-12-18 |
| KL | KLM Royal Dutch Airlines | MARSH-01 | Aircraft Marshalling & Chocks | 20 | 20.00 | 2026-10-15 | 2026-12-09 |
| QR | Qatar Airways | MARSH-01 | Aircraft Marshalling & Chocks | 20 | 20.00 | 2026-10-07 | 2026-12-18 |
| KL | KLM Royal Dutch Airlines | TECH-TRN | Transit Line Technical Check | 19 | 19.00 | 2026-10-02 | 2026-12-19 |
| OS | Austrian Airlines | DEICE-T1 | De-icing Fluid Type I Application | 19 | 7402.98 | 2026-10-01 | 2026-12-20 |
| QR | Qatar Airways | PUSH-01 | Aircraft Pushback & Towing | 19 | 19.00 | 2026-10-01 | 2026-12-18 |
| AF | Air France | PUSH-01 | Aircraft Pushback & Towing | 18 | 18.00 | 2026-10-01 | 2026-12-18 |

### Q07: Працівники з навантаженням вище середнього за посадою

- **Бізнес-правила:** БП-7, БП-8, БП-9
- **Опис:** Перелік перонного персоналу, чия кількість призначень у IV кварталі 2026 року перевищує середній показник по відповідній посаді (корельований підзапит у WHERE).
- **Кількість рядків (`row_count`):** `18`

| employee_id | personnel_number | full_name | position | permit_category | assigned_roles | q4_assignments_count |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | EMP-0020 | Коваленко Олег | Ramp Shift Supervisor | L4_FUEL_DEICE | RampAgent, RampSupervisor | 297 |
| 22 | EMP-0022 | Сидоренко Дмитро | Ramp Shift Supervisor | L4_FUEL_DEICE | RampAgent, RampSupervisor | 296 |
| 64 | EMP-0064 | Савченко Роман | Fueling & De-icing Specialist | L4_FUEL_DEICE | EquipmentOperator, RampAgent | 296 |
| 75 | EMP-0075 | Мельник Денис | Fueling & De-icing Specialist | L4_FUEL_DEICE | EquipmentOperator, RampAgent | 296 |
| 24 | EMP-0024 | Савченко Вікторія | Ramp Shift Supervisor | L4_FUEL_DEICE | RampAgent, RampSupervisor | 295 |
| 65 | EMP-0065 | Марченко Світлана | Fueling & De-icing Specialist | L4_FUEL_DEICE | EquipmentOperator, RampAgent | 295 |
| 26 | EMP-0026 | Ткаченко Ірина | Ramp Shift Supervisor | L4_FUEL_DEICE | RampAgent, RampSupervisor | 294 |
| 39 | EMP-0039 | Гриценко Віталій | GSE Equipment Operator | L2_GSE | EquipmentOperator, RampAgent | 106 |
| 27 | EMP-0027 | Руденко Людмила | Senior Ramp Agent | L1_RAMP | EquipmentOperator, RampAgent | 79 |
| 40 | EMP-0040 | Коваленко Марія | GSE Equipment Operator | L2_GSE | EquipmentOperator, RampAgent | 75 |

### Q08: Тижневий табель залучення перонних працівників (01–08 листопада 2026)

- **Бізнес-правила:** БП-8, БП-9
- **Опис:** Кількість відпрацьованих нарядів та сумарна тривалість змін працівників за перший тиждень листопада 2026 року (Benchmark #2).
- **Кількість рядків (`row_count`):** `38`

| employee_id | personnel_number | full_name | position | orders_count | total_hours_worked |
| --- | --- | --- | --- | --- | --- |
| 69 | EMP-0069 | Шевченко Віталій | Fueling & De-icing Specialist | 11 | 5.25 |
| 71 | EMP-0071 | Павленко Андрій | Fueling & De-icing Specialist | 11 | 4.85 |
| 67 | EMP-0067 | Руденко Олена | Fueling & De-icing Specialist | 10 | 4.75 |
| 72 | EMP-0072 | Кравченко Богдан | Fueling & De-icing Specialist | 11 | 4.72 |
| 76 | EMP-0076 | Петренко Оксана | Fueling & De-icing Specialist | 10 | 4.65 |
| 74 | EMP-0074 | Іваненко Максим | Fueling & De-icing Specialist | 10 | 4.63 |
| 70 | EMP-0070 | Мороз Марія | Fueling & De-icing Specialist | 11 | 4.52 |
| 68 | EMP-0068 | Левченко Василь | Fueling & De-icing Specialist | 10 | 4.35 |
| 73 | EMP-0073 | Лисенко Катерина | Fueling & De-icing Specialist | 10 | 4.25 |
| 20 | EMP-0020 | Коваленко Олег | Ramp Shift Supervisor | 10 | 4.20 |

### Q09: Напрацювання спецтехніки GSE у порівнянні із середнім по типу

- **Бізнес-правила:** БП-10, БП-11
- **Опис:** Мотогодини кожної справної одиниці наземної техніки та відхилення від середнього напрацювання для відповідного типу обладнання (скалярний підзапит у SELECT).
- **Кількість рядків (`row_count`):** `54`

| inventory_number | equipment_type_name | model | total_assignments | total_engine_hours | type_avg_engine_hours |
| --- | --- | --- | --- | --- | --- |
| GSE-04-004 | Ground Power Unit (GPU) | Houchin 690 GPU | 541 | 282.65 | 275.56 |
| GSE-04-020 | Ground Power Unit (GPU) | Houchin 690 GPU | 541 | 278.01 | 275.56 |
| GSE-04-036 | Ground Power Unit (GPU) | Houchin 690 GPU | 542 | 275.15 | 275.56 |
| GSE-04-028 | Ground Power Unit (GPU) | Houchin 690 GPU | 541 | 274.65 | 275.56 |
| GSE-04-052 | Ground Power Unit (GPU) | Houchin 690 GPU | 539 | 274.27 | 275.56 |
| GSE-04-012 | Ground Power Unit (GPU) | Houchin 690 GPU | 543 | 272.67 | 275.56 |
| GSE-03-051 | Passenger Stairs | TLD ABS-580 | 656 | 272.16 | 268.17 |
| GSE-04-044 | Ground Power Unit (GPU) | Houchin 690 GPU | 539 | 271.54 | 275.56 |
| GSE-03-035 | Passenger Stairs | TLD ABS-580 | 653 | 270.69 | 268.17 |
| GSE-03-043 | Passenger Stairs | TLD ABS-580 | 654 | 269.87 | 268.17 |

### Q10: Рейтинг авіакомпаній за перевищенням норми часу розвороту

- **Бізнес-правила:** БП-5
- **Опис:** Порівняння середньої фактичної тривалості розвороту ПС із нормативним мінімумом для типу ПС по кожній авіакомпанії (підзапит у FROM).
- **Кількість рядків (`row_count`):** `12`

| airline_iata | airline_name | completed_turnarounds | avg_actual_min | avg_norm_min | avg_buffer_above_norm_min |
| --- | --- | --- | --- | --- | --- |
| PS | Ukraine International Airlines | 449 | 83.5 | 36.2 | 47.3 |
| AF | Air France | 439 | 92.1 | 45.1 | 47.0 |
| CV | Cargolux Airlines | 335 | 119.8 | 73.2 | 46.6 |
| TK | Turkish Airlines | 446 | 105.8 | 59.6 | 46.2 |
| QR | Qatar Airways | 456 | 93.8 | 47.8 | 46.0 |
| OS | Austrian Airlines | 444 | 87.3 | 41.4 | 45.9 |
| KL | KLM Royal Dutch Airlines | 451 | 101.9 | 56.1 | 45.8 |
| LH | Lufthansa | 440 | 89.7 | 44.0 | 45.7 |
| W6 | Wizz Air | 448 | 103.1 | 57.5 | 45.6 |
| LO | LOT Polish Airlines | 442 | 95.1 | 49.7 | 45.4 |

### Q11: Завантаження спецтехніки GSE за два тижні листопада 2026

- **Бізнес-правила:** БП-10, БП-11
- **Опис:** Сумарні призначення та напрацьовані мотогодини спецтехніки у вікні 01–15 листопада 2026 року в розрізі одиниць і типів GSE (Benchmark #3).
- **Кількість рядків (`row_count`):** `54`

| equipment_id | inventory_number | equipment_type_name | assignments_count | total_engine_hours |
| --- | --- | --- | --- | --- |
| 51 | GSE-03-051 | Passenger Stairs | 9 | 4.12 |
| 27 | GSE-03-027 | Passenger Stairs | 9 | 3.99 |
| 12 | GSE-04-012 | Ground Power Unit (GPU) | 8 | 3.91 |
| 11 | GSE-03-011 | Passenger Stairs | 9 | 3.89 |
| 44 | GSE-04-044 | Ground Power Unit (GPU) | 7 | 3.82 |
| 20 | GSE-04-020 | Ground Power Unit (GPU) | 7 | 3.73 |
| 28 | GSE-04-028 | Ground Power Unit (GPU) | 7 | 3.67 |
| 19 | GSE-03-019 | Passenger Stairs | 8 | 3.64 |
| 4 | GSE-04-004 | Ground Power Unit (GPU) | 7 | 3.61 |
| 35 | GSE-03-035 | Passenger Stairs | 9 | 3.45 |

### Q12: Інспектори, що виконували повірку спецтехніки підвищеної небезпеки

- **Бізнес-правила:** БП-7, БП-8, БП-12
- **Опис:** Звіт щодо сертифікованих інспекторів GSEInspector, які підписували акти огляду тягачів та паливо-обливної техніки (підзапит IN).
- **Кількість рядків (`row_count`):** `12`

| personnel_number | full_name | required_permit_category | inspections_count | passed_count | non_passed_count | last_inspection_date |
| --- | --- | --- | --- | --- | --- | --- |
| EMP-0013 | Лисенко Катерина | L3_TOW | 9 | 9 | 0 | 2026-01-01 |
| EMP-0014 | Іваненко Максим | L3_TOW | 9 | 9 | 0 | 2026-01-01 |
| EMP-0010 | Мороз Марія | L4_FUEL_DEICE | 8 | 7 | 1 | 2026-03-10 |
| EMP-0011 | Павленко Андрій | L4_FUEL_DEICE | 8 | 7 | 1 | 2026-03-10 |
| EMP-0009 | Шевченко Віталій | L3_TOW | 7 | 6 | 1 | 2026-01-01 |
| EMP-0009 | Шевченко Віталій | L4_FUEL_DEICE | 6 | 6 | 0 | 2026-01-01 |
| EMP-0010 | Мороз Марія | L3_TOW | 6 | 6 | 0 | 2026-01-01 |
| EMP-0011 | Павленко Андрій | L3_TOW | 6 | 6 | 0 | 2026-01-01 |
| EMP-0012 | Кравченко Богдан | L3_TOW | 6 | 6 | 0 | 2026-01-01 |
| EMP-0012 | Кравченко Богдан | L4_FUEL_DEICE | 6 | 6 | 0 | 2026-01-01 |

### Q13: Послуги для широкофюзеляжних ПС E із тарифом вище всіх послуг Cabin & Catering

- **Бізнес-правила:** БП-13
- **Опис:** Пошук високовартісних послуг 2026 року для категорії ПС E, чинна ціна яких перевищує всі тарифи категорії Cabin & Catering (підзапит > ALL).
- **Кількість рядків (`row_count`):** `3`

| service_category_name | service_code | service_name | measurement_unit | unit_price | currency | valid_from |
| --- | --- | --- | --- | --- | --- | --- |
| Technical & Power | ASU-START | Air Start Unit Engine Support | service | 312.48 | USD | 2026-01-01 |
| Technical & Power | TECH-TRN | Transit Line Technical Check | service | 277.76 | USD | 2026-01-01 |
| Ramp Handling | PUSH-01 | Aircraft Pushback & Towing | service | 251.72 | USD | 2026-01-01 |

### Q14: Топ-3 найдохідніші послуги в кожній категорії за 2024–2026 роки

- **Бізнес-правила:** БП-6, БП-17
- **Опис:** Ранжування видів наземних послуг за фактичною виставленою виручкою в межах кожної категорії з використанням CTE та RANK().
- **Кількість рядків (`row_count`):** `16`

| category_name | category_rank | service_code | service_name | billed_orders_count | total_revenue |
| --- | --- | --- | --- | --- | --- |
| Cabin & Catering | 1 | CATER-ULD | Inflight Catering Uplift | 1288 | 395075.70 |
| Cabin & Catering | 2 | WATER-SRV | Potable Water Servicing | 1253 | 249671.01 |
| Cabin & Catering | 3 | CABIN-CLN | Aircraft Cabin Turnaround Cleaning | 1313 | 169534.31 |
| De-icing & Winter | 1 | ANTIICE-4 | Anti-icing Fluid Type IV Protection | 1513 | 3722262.37 |
| De-icing & Winter | 2 | DEICE-T1 | De-icing Fluid Type I Application | 1544 | 2955022.94 |
| De-icing & Winter | 3 | ENG-WARM | Winter Engine Pre-heating | 1505 | 417102.61 |
| Fueling | 1 | FUEL-JET | Jet A-1 Refueling Service | 1528 | 1311111.52 |
| Passenger & Baggage | 1 | PRM-ASST | PRM Passenger Assistance | 1264 | 4649715.99 |
| Passenger & Baggage | 2 | PAX-BUS | Passenger Apron Transfer | 1278 | 686268.81 |
| Passenger & Baggage | 3 | CARGO-ULD | Cargo ULD Pallet Handling | 217 | 386436.36 |

### Q15: Аудит повірок і виявлення проблемної спецтехніки GSE

- **Бізнес-правила:** БП-10, БП-12
- **Опис:** Зведення пройдених і непройдених оглядів по одиницях GSE з відбором техніки у непрацездатному статусі або з проваленими/відсутніми актуальними повірками.
- **Кількість рядків (`row_count`):** `6`

| inventory_number | equipment_type_name | model | equipment_status | total_inspections | passed_inspections | failed_or_cond_inspections | latest_valid_until |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GSE-02-058 | Belt Loader | TLD NBL-180 | InspectionExpired | 2 | 2 | 0 | 2026-06-30 |
| GSE-03-059 | Passenger Stairs | TLD ABS-580 | InspectionExpired | 2 | 2 | 0 | 2026-06-30 |
| GSE-05-060 | Aircraft Pushback Tractor | Goldhofer AST-1X | Retired | 1 | 0 | 1 | 2024-12-31 |
| GSE-01-057 | Baggage Tractor | TLD JET-16 | UnderRepair | 2 | 1 | 1 | 2026-09-10 |
| GSE-07-055 | Fuel Hydrant Dispenser / Bowse | Titan Aviation Hydrant | UnderRepair | 2 | 1 | 1 | 2026-09-10 |
| GSE-08-056 | De-icing / Anti-icing Truck | Vestergaard Elephant Beta | UnderRepair | 2 | 1 | 1 | 2026-09-10 |

### Q16: Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026

- **Бізнес-правила:** БП-16, БП-17, БП-18
- **Опис:** Вибірка позицій рахунків-фактур авіакомпанії LH за жовтень 2026 року із прив'язкою до договору, наряду та виду послуги (Benchmark #4).
- **Кількість рядків (`row_count`):** `64`

| airline_iata | contract_number | invoice_number | issue_date | invoice_status | service_order_id | tariff_id | service_code | service_name | line_amount |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25258 | 99 | GPU-PWR | Ground Power Unit 400Hz | 79.80 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25259 | 261 | WATER-SRV | Potable Water Servicing | 280.88 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25260 | 207 | PAX-BUS | Passenger Apron Transfer | 393.80 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25261 | 315 | DEICE-T1 | De-icing Fluid Type I Application | 2382.06 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25262 | 171 | BAG-LOAD | Baggage Loading & Unloading | 171.58 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25348 | 276 | LAV-SRV | Lavatory Servicing | 90.72 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25349 | 240 | CABIN-CLN | Aircraft Cabin Turnaround Cleaning | 110.88 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25350 | 132 | TECH-TRN | Transit Line Technical Check | 161.28 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25351 | 150 | STAIR-PAX | Passenger Boarding Stairs | 40.27 |
| LH | SGHA-2026-01014 | INV-2026-010394 | 2026-10-31 | Paid | 25352 | 348 | ENG-WARM | Winter Engine Pre-heating | 159.72 |

### Q17: Помісячна виручка аеропорту з наростаючим підсумком (2024–2026)

- **Бізнес-правила:** БП-2, БП-16
- **Опис:** Динаміка місячних виставлених сум за договорами SGHA із розрахунком кумулятивної виручки через віконну функцію SUM() OVER.
- **Кількість рядків (`row_count`):** `34`

| billing_month | invoices_count | monthly_revenue | cumulative_revenue |
| --- | --- | --- | --- |
| 2024-01-01 | 10 | 352864.00 | 352864.00 |
| 2024-02-01 | 12 | 472699.20 | 825563.20 |
| 2024-03-01 | 12 | 463491.59 | 1289054.79 |
| 2024-04-01 | 12 | 481857.23 | 1770912.02 |
| 2024-05-01 | 12 | 475116.79 | 2246028.81 |
| 2024-06-01 | 12 | 525141.04 | 2771169.85 |
| 2024-07-01 | 12 | 502221.20 | 3273391.05 |
| 2024-08-01 | 12 | 464924.63 | 3738315.68 |
| 2024-09-01 | 12 | 416597.30 | 4154912.98 |
| 2024-10-01 | 12 | 569232.30 | 4724145.28 |

### Q18: Рейтинг авіакомпаній за затримками з вини хендлера (GroundHandler)

- **Бізнес-правила:** БП-14, БП-15
- **Опис:** Ранжування перевізників за хвилинами затримок із відповідальною стороною GroundHandler та часткою у загальних затримках хендлера.
- **Кількість рядків (`row_count`):** `12`

| delay_rank | airline_iata | airline_name | incidents_count | total_delay_minutes | share_pct |
| --- | --- | --- | --- | --- | --- |
| 1 | FR | Ryanair | 88 | 3793 | 11.21 |
| 2 | QR | Qatar Airways | 88 | 3577 | 10.58 |
| 3 | W6 | Wizz Air | 73 | 3180 | 9.40 |
| 4 | EK | Emirates | 69 | 3162 | 9.35 |
| 5 | KL | KLM Royal Dutch Airlines | 76 | 2938 | 8.69 |
| 6 | OS | Austrian Airlines | 63 | 2821 | 8.34 |
| 7 | LH | Lufthansa | 68 | 2709 | 8.01 |
| 8 | TK | Turkish Airlines | 68 | 2649 | 7.83 |
| 9 | LO | LOT Polish Airlines | 68 | 2622 | 7.75 |
| 10 | AF | Air France | 58 | 2533 | 7.49 |

### Q19: Вплив видів наземних нарядів на затримки рейсів

- **Бізнес-правила:** БП-14, БП-15
- **Опис:** Аналіз зв'язку між проблемними нарядами конкретних послуг та тривалістю зафіксованих затримок рейсів (мінімум 5 інцидентів).
- **Кількість рядків (`row_count`):** `46`

| service_code | service_name | primary_delay_code | incidents_count | total_delay_minutes | avg_delay_minutes |
| --- | --- | --- | --- | --- | --- |
| MARSH-01 | Aircraft Marshalling & Chocks | 36 | 9 | 375 | 41.7 |
| PUSH-01 | Aircraft Pushback & Towing | 41 | 8 | 346 | 43.3 |
| GPU-PWR | Ground Power Unit 400Hz | 51 | 6 | 312 | 52.0 |
| CATER-ULD | Inflight Catering Uplift | 38 | 6 | 297 | 49.5 |
| DEICE-T1 | De-icing Fluid Type I Application | 34 | 5 | 295 | 59.0 |
| PRM-ASST | PRM Passenger Assistance | 89 | 7 | 294 | 42.0 |
| TECH-TRN | Transit Line Technical Check | 38 | 6 | 288 | 48.0 |
| WATER-SRV | Potable Water Servicing | 39 | 5 | 284 | 56.8 |
| ENG-WARM | Winter Engine Pre-heating | 37 | 6 | 283 | 47.2 |
| MARSH-01 | Aircraft Marshalling & Chocks | 39 | 6 | 281 | 46.8 |

### Q20: Фінансовий аудит дебіторських рахунків (Issued/Overdue) та звірка сум

- **Бізнес-правила:** БП-16, БП-17
- **Опис:** Перевірка відповідності invoice.total_amount сумі рядків invoice_line для відкритих та прострочених рахунків із зазначенням автора білінгу.
- **Кількість рядків (`row_count`):** `30`

| invoice_number | airline_iata | contract_number | issue_date | due_date | status | issued_by_name | lines_count | header_total_amount | calculated_lines_sum | discrepancy_amount |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| INV-2024-010044 | QR | SGHA-2024-01010 | 2024-04-30 | 2024-05-30 | Overdue | Олійник Наталія | 50 | 29275.01 | 29275.01 | 0.00 |
| INV-2024-010055 | OS | SGHA-2024-01009 | 2024-05-31 | 2024-06-15 | Overdue | Мельник Денис | 62 | 38894.61 | 38894.61 | 0.00 |
| INV-2024-010060 | LH | SGHA-2024-01002 | 2024-06-30 | 2024-08-14 | Overdue | Петренко Оксана | 62 | 50747.66 | 50747.66 | 0.00 |
| INV-2024-010069 | EK | SGHA-2024-01011 | 2024-06-30 | 2024-08-14 | Overdue | Мельник Денис | 60 | 29696.14 | 29696.14 | 0.00 |
| INV-2024-010095 | PS | SGHA-2024-01001 | 2024-09-30 | 2024-10-30 | Overdue | Олійник Наталія | 52 | 17324.59 | 17324.59 | 0.00 |
| INV-2024-010098 | TK | SGHA-2024-01004 | 2024-09-30 | 2024-10-30 | Overdue | Мельник Денис | 59 | 31527.38 | 31527.38 | 0.00 |
| INV-2024-010102 | KL | SGHA-2024-01008 | 2024-09-30 | 2024-11-14 | Overdue | Олійник Наталія | 58 | 45924.22 | 45924.22 | 0.00 |
| INV-2024-010136 | W6 | SGHA-2024-01006 | 2024-12-31 | 2025-01-15 | Overdue | Кузьменко Володимир | 72 | 71592.37 | 71592.37 | 0.00 |
| INV-2025-010145 | LO | SGHA-2024-01003 | 2025-01-31 | 2025-02-15 | Overdue | Петренко Оксана | 70 | 46673.01 | 46673.01 | 0.00 |
| INV-2025-010143 | PS | SGHA-2024-01001 | 2025-01-31 | 2025-03-02 | Overdue | Кузьменко Володимир | 58 | 32063.80 | 32063.80 | 0.00 |

### Q21: Динаміка тарифної сітки 2024–2026 для середньомагістральних ПС (C)

- **Бізнес-правила:** БП-13
- **Опис:** Порівняння тарифів сусідніх років для категорії розмаху крила C із розрахунком відсоткової зміни ціни за допомогою віконної функції LAG().
- **Кількість рядків (`row_count`):** `60`

| service_category_name | service_code | service_name | valid_from | unit_price | prev_unit_price | price_change_pct |
| --- | --- | --- | --- | --- | --- | --- |
| Cabin & Catering | CABIN-CLN | Aircraft Cabin Turnaround Cleaning | 2024-01-01 | 110.00 |  |  |
| Cabin & Catering | CABIN-CLN | Aircraft Cabin Turnaround Cleaning | 2025-01-01 | 116.60 | 110.00 | 6.00 |
| Cabin & Catering | CABIN-CLN | Aircraft Cabin Turnaround Cleaning | 2026-01-01 | 123.20 | 116.60 | 5.66 |
| Cabin & Catering | CATER-ULD | Inflight Catering Uplift | 2024-01-01 | 38.00 |  |  |
| Cabin & Catering | CATER-ULD | Inflight Catering Uplift | 2025-01-01 | 40.28 | 38.00 | 6.00 |
| Cabin & Catering | CATER-ULD | Inflight Catering Uplift | 2026-01-01 | 42.56 | 40.28 | 5.66 |
| Cabin & Catering | LAV-SRV | Lavatory Servicing | 2024-01-01 | 90.00 |  |  |
| Cabin & Catering | LAV-SRV | Lavatory Servicing | 2025-01-01 | 95.40 | 90.00 | 6.00 |
| Cabin & Catering | LAV-SRV | Lavatory Servicing | 2026-01-01 | 100.80 | 95.40 | 5.66 |
| Cabin & Catering | WATER-SRV | Potable Water Servicing | 2024-01-01 | 0.45 |  |  |

### Q22: Верифікація ієрархії перонних допусків бригад і спецтехніки

- **Бізнес-правила:** БП-8, БП-10
- **Опис:** Контроль достатності категорії допуску виконавця відносно вимог закріпленої спецтехніки на останніх 50 виконаних нарядах листопада–грудня 2026 року.
- **Кількість рядків (`row_count`):** `50`

| service_order_id | planned_start | personnel_number | full_name | employee_permit | inventory_number | required_permit | permit_compliance_check |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 30754 | 2026-12-20 15:08:00+00 | EMP-0068 | Левченко Василь | L4_FUEL_DEICE | GSE-08-016 | L4_FUEL_DEICE | Compliant |
| 30754 | 2026-12-20 15:08:00+00 | EMP-0069 | Шевченко Віталій | L4_FUEL_DEICE | GSE-08-016 | L4_FUEL_DEICE | Compliant |
| 30762 | 2026-12-20 14:56:00+00 | EMP-0065 | Марченко Світлана | L4_FUEL_DEICE | GSE-03-011 | L2_GSE | Compliant |
| 30762 | 2026-12-20 14:56:00+00 | EMP-0066 | Ткаченко Артем | L4_FUEL_DEICE | GSE-03-011 | L2_GSE | Compliant |
| 30727 | 2026-12-20 12:12:00+00 | EMP-0075 | Мельник Денис | L4_FUEL_DEICE | GSE-01-001 | L1_RAMP | Compliant |
| 30726 | 2026-12-20 11:54:00+00 | EMP-0064 | Савченко Роман | L4_FUEL_DEICE | GSE-03-011 | L2_GSE | Compliant |
| 30726 | 2026-12-20 11:54:00+00 | EMP-0065 | Марченко Світлана | L4_FUEL_DEICE | GSE-03-011 | L2_GSE | Compliant |
| 30699 | 2026-12-20 11:29:00+00 | EMP-0039 | Гриценко Віталій | L2_GSE | GSE-03-019 | L2_GSE | Compliant |
| 30645 | 2026-12-20 08:37:00+00 | EMP-0026 | Ткаченко Ірина | L4_FUEL_DEICE | GSE-05-029 | L3_TOW | Compliant |
| 30645 | 2026-12-20 08:37:00+00 | EMP-0064 | Савченко Роман | L4_FUEL_DEICE | GSE-05-029 | L3_TOW | Compliant |

---

## 2. Збережені функції (`sql/05_functions_procedures.sql`)

### `fn_get_active_tariff`

- **Кількість рядків (`row_count`):** `1`

| tariff_id | unit_price | currency | valid_from | valid_to |
| --- | --- | --- | --- | --- |
| 15 | 112.84 | USD | 2026-01-01 |  |

### `fn_find_available_stands`

- **Кількість рядків (`row_count`):** `28`

| stand_id | stand_number | terminal_code | stand_type_name | max_wingspan_category | has_fixed_power | has_fuel_hydrant |
| --- | --- | --- | --- | --- | --- | --- |
| 7 | 107R | T1 | Remote | B | f | f |
| 8 | 108R | T1 | Remote | B | f | f |
| 21 | 211R | T2 | Remote | B | f | f |
| 22 | 212R | T2 | Remote | B | f | f |
| 1 | 101 | T1 | Contact (Jetbridge) | C | t | t |
| 2 | 102 | T1 | Contact (Jetbridge) | C | t | t |
| 3 | 103 | T1 | Contact (Jetbridge) | C | t | t |
| 4 | 104 | T1 | Contact (Jetbridge) | C | t | t |
| 9 | 109R | T1 | Remote | C | t | f |
| 10 | 110R | T1 | Remote | C | t | f |

### `fn_calculate_turnaround_cost`

- **Кількість рядків (`row_count`):** `10`

| turnaround_id | arrival_flight_number | total_cost |
| --- | --- | --- |
| 1 | TK103 | 690.52 |
| 2 | AF106 | 2459.23 |
| 3 | LH109 | 2613.20 |
| 4 | W6112 | 849.25 |
| 5 | AF115 | 356.25 |
| 6 | OS118 | 3738.47 |
| 7 | OS121 | 873.32 |
| 8 | QR124 | 2782.39 |
| 9 | FR127 | 2420.81 |
| 10 | LO130 | 1895.23 |

### `fn_get_expiring_permits_and_inspections`

- **Кількість рядків (`row_count`):** `123`

| resource_type | resource_id | resource_code | resource_name | expiry_date | days_remaining |
| --- | --- | --- | --- | --- | --- |
| GSEInspection | 58 | GSE-02-058 | Belt Loader (TLD NBL-180) | 2026-06-30 | -163 |
| GSEInspection | 59 | GSE-03-059 | Passenger Stairs (TLD ABS-580) | 2026-06-30 | -163 |
| GSEInspection | 55 | GSE-07-055 | Fuel Hydrant Dispenser / Bowse (Titan Aviation Hydrant) | 2026-09-10 | -91 |
| GSEInspection | 56 | GSE-08-056 | De-icing / Anti-icing Truck (Vestergaard Elephant Beta) | 2026-09-10 | -91 |
| GSEInspection | 57 | GSE-01-057 | Baggage Tractor (TLD JET-16) | 2026-09-10 | -91 |
| EmployeePermit | 28 | EMP-0028 | Левченко Юрій | 2027-01-02 | 23 |
| EmployeePermit | 40 | EMP-0040 | Коваленко Марія | 2027-01-02 | 23 |
| EmployeePermit | 52 | EMP-0052 | Кравченко Дмитро | 2027-01-02 | 23 |
| EmployeePermit | 65 | EMP-0065 | Марченко Світлана | 2027-01-02 | 23 |
| GSEInspection | 5 | GSE-05-005 | Aircraft Pushback Tractor (Goldhofer AST-1X) | 2027-01-05 | 26 |

### `fn_airline_delay_stats`

- **Кількість рядків (`row_count`):** `24`

| iata_delay_code | delay_reason | responsible_party | incidents_count | total_delay_minutes | avg_delay_minutes |
| --- | --- | --- | --- | --- | --- |
| 35 | Aircraft cabin cleaning delay | GroundHandler | 80 | 3646 | 45.58 |
| 37 | Catering late delivery or loading | ThirdParty | 88 | 3506 | 39.84 |
| 39 | Technical ground power / pushback delay | GroundHandler | 75 | 3421 | 45.61 |
| 36 | Fueling / defueling delay | GroundHandler | 79 | 3360 | 42.53 |
| 85 | Mandatory airport security check | AirportAuthority | 76 | 3309 | 43.54 |
| 75 | De-icing / anti-icing of aircraft | Weather | 81 | 3291 | 40.63 |
| 22 | Late cargo positioning to aircraft | GroundHandler | 75 | 3290 | 43.87 |
| 71 | Departure airport weather below minima | Weather | 82 | 3281 | 40.01 |
| 32 | Loading / unloading delay | GroundHandler | 81 | 3274 | 40.42 |
| 31 | Aircraft documentation / loadsheet late | GroundHandler | 82 | 3215 | 39.21 |

### `fn_equipment_utilization_rate`

- **Кількість рядків (`row_count`):** `60`

| equipment_id | inventory_number | equipment_type_name | assignments_count | total_assigned_hours | total_engine_hours | utilization_pct |
| --- | --- | --- | --- | --- | --- | --- |
| 55 | GSE-07-055 | Fuel Hydrant Dispenser / Bowse | 0 | 336.00 | 0.00 | 100.00 |
| 56 | GSE-08-056 | De-icing / Anti-icing Truck | 0 | 336.00 | 0.00 | 100.00 |
| 57 | GSE-01-057 | Baggage Tractor | 0 | 336.00 | 0.00 | 100.00 |
| 58 | GSE-02-058 | Belt Loader | 0 | 336.00 | 0.00 | 100.00 |
| 59 | GSE-03-059 | Passenger Stairs | 0 | 336.00 | 0.00 | 100.00 |
| 60 | GSE-05-060 | Aircraft Pushback Tractor | 0 | 336.00 | 0.00 | 100.00 |
| 51 | GSE-03-051 | Passenger Stairs | 9 | 4.85 | 4.12 | 1.44 |
| 27 | GSE-03-027 | Passenger Stairs | 9 | 4.70 | 3.99 | 1.40 |
| 11 | GSE-03-011 | Passenger Stairs | 9 | 4.58 | 3.89 | 1.36 |
| 12 | GSE-04-012 | Ground Power Unit (GPU) | 8 | 4.58 | 3.91 | 1.36 |

---

## 3. Представлення та матеріалізоване представлення (`sql/06_views.sql`)

### `vw_active_turnaround_board`

- **Загальна кількість рядків (`COUNT(*)`):** `1422`

| turnaround_id | airline_iata | airline_name | aircraft_registration | aircraft_type_icao | wingspan_category | arrival_flight_number | departure_flight_number | terminal_code | stand_number | scheduled_arrival | actual_arrival | scheduled_departure | actual_departure | flight_category | turnaround_status | total_orders | completed_orders |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | TK | Turkish Airlines | TC-MCS | E195 | C | TK103 | TK104 | T2 | 201 | 2024-01-01 04:10:00+00 | 2024-01-01 04:12:00+00 | 2024-01-01 05:20:00+00 | 2024-01-01 05:32:00+00 | Scheduled | Completed | 5 | 5 |
| 6 | OS | Austrian Airlines | OE-BLV | A359 | E | OS118 | OS119 | T2 | 202 | 2024-01-01 17:26:00+00 | 2024-01-01 17:34:00+00 | 2024-01-01 19:48:00+00 | 2024-01-01 19:59:00+00 | Scheduled | Completed | 5 | 5 |
| 11 | OS | Austrian Airlines | OE-VXZ | AT76 | C | OS133 | OS134 | T2 | DEI-2 | 2024-01-02 07:39:00+00 | 2024-01-02 07:47:00+00 | 2024-01-02 08:31:00+00 | 2024-01-02 08:44:00+00 | Scheduled | Completed | 4 | 4 |
| 18 | CV | Cargolux Airlines | LX-UME | B763 | D | CV154 | CV155 | T1 | 106 | 2024-01-03 22:47:00+00 | 2024-01-03 22:52:00+00 | 2024-01-04 00:47:00+00 | 2024-01-04 00:52:00+00 | Cargo | Completed | 6 | 6 |
| 20 | FR | Ryanair | EI-TBJ | C208 | A | FR160 | FR161 | T1 | 110R | 2024-01-04 10:46:00+00 | 2024-01-04 10:52:00+00 | 2024-01-04 11:37:00+00 | 2024-01-04 11:40:00+00 | Scheduled | Completed | 5 | 5 |
| 29 | LO | LOT Polish Airlines | SP-NNN | A359 | E | LO187 | LO188 | T2 | DEI-2 | 2024-01-06 08:27:00+00 | 2024-01-06 08:28:00+00 | 2024-01-06 10:49:00+00 | 2024-01-06 11:01:00+00 | Scheduled | Completed | 5 | 5 |
| 30 | LO | LOT Polish Airlines | SP-JVH | AT76 | C | LO190 | LO191 | T1 | 104 | 2024-01-06 17:36:00+00 | 2024-01-06 17:39:00+00 | 2024-01-06 18:44:00+00 | 2024-01-06 18:52:00+00 | Scheduled | Completed | 6 | 6 |
| 36 | AF | Air France | FG-VXZ | B763 | D | AF208 | AF209 | CARGO | C03 | 2024-01-09 06:02:00+00 | 2024-01-09 06:05:00+00 | 2024-01-09 07:53:00+00 | 2024-01-09 07:58:00+00 | Scheduled | Completed | 5 | 5 |
| 68 | EK | Emirates | A6-LRX | B763 | D | EK304 | EK305 | CARGO | C01 | 2024-01-18 09:44:00+00 | 2024-01-18 09:44:00+00 | 2024-01-18 11:40:00+00 | 2024-01-18 11:49:00+00 | Scheduled | Completed | 5 | 5 |
| 74 | QR | Qatar Airways | A7-ESG | B748 | F | QR322 | QR323 | T2 | 204 | 2024-01-19 09:29:00+00 | 2024-01-19 09:33:00+00 | 2024-01-19 11:35:00+00 | 2024-01-19 11:41:00+00 | Scheduled | Completed | 4 | 4 |

### `vw_gse_compliance_status`

- **Загальна кількість рядків (`COUNT(*)`):** `60`

| equipment_id | inventory_number | equipment_type_name | required_permit_category | model | manufacture_year | equipment_status | last_inspection_id | last_inspection_date | inspection_valid_until | last_inspection_result | compliance_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | GSE-01-001 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2015 | Serviceable | 3 | 2026-01-01 | 2027-12-31 | Passed | Compliant |
| 9 | GSE-01-009 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2023 | Serviceable | 27 | 2026-01-01 | 2027-12-31 | Passed | Compliant |
| 17 | GSE-01-017 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2020 | Serviceable | 51 | 2026-01-01 | 2027-01-05 | Passed | ExpiringSoon |
| 25 | GSE-01-025 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2017 | Serviceable | 75 | 2026-01-01 | 2027-12-31 | Passed | Compliant |
| 33 | GSE-01-033 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2014 | Serviceable | 99 | 2026-01-01 | 2027-12-31 | Passed | Compliant |
| 41 | GSE-01-041 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2022 | Serviceable | 123 | 2026-01-01 | 2027-01-05 | Passed | ExpiringSoon |
| 49 | GSE-01-049 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2019 | Serviceable | 147 | 2026-01-01 | 2027-12-31 | Passed | Compliant |
| 57 | GSE-01-057 | Baggage Tractor | L1_RAMP | TLD JET-16 | 2016 | UnderRepair | 168 | 2026-03-10 | 2026-09-10 | Failed | Expired |
| 2 | GSE-02-002 | Belt Loader | L1_RAMP | TLD NBL-180 | 2016 | Serviceable | 6 | 2026-01-01 | 2027-12-31 | Passed | Compliant |
| 10 | GSE-02-010 | Belt Loader | L1_RAMP | TLD NBL-180 | 2024 | Serviceable | 30 | 2026-01-01 | 2027-12-31 | Passed | Compliant |

### `vw_airline_billing_summary`

- **Загальна кількість рядків (`COUNT(*)`):** `24`

| airline_id | airline_iata | airline_name | contract_id | contract_number | contract_status | valid_from | valid_to | invoices_count | billed_lines_count | total_billed_amount | paid_amount | open_balance_amount | overdue_amount |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 | AF | Air France | 19 | SGHA-2026-01019 | Active | 2026-01-01 | 2027-12-31 | 9 | 514 | 364214.38 | 364214.38 | 0.00 | 0.00 |
| 7 | AF | Air France | 7 | SGHA-2024-01007 | Expired | 2024-01-01 | 2025-12-31 | 24 | 1408 | 927348.15 | 927348.15 | 0.00 | 0.00 |
| 12 | CV | Cargolux Airlines | 24 | SGHA-2026-01024 | Active | 2026-01-01 | 2027-12-31 | 9 | 379 | 439234.94 | 385602.18 | 53632.76 | 53632.76 |
| 12 | CV | Cargolux Airlines | 12 | SGHA-2024-01012 | Expired | 2024-01-01 | 2025-12-31 | 22 | 990 | 951911.99 | 951911.99 | 0.00 | 0.00 |
| 11 | EK | Emirates | 23 | SGHA-2026-01023 | Active | 2026-01-01 | 2027-12-31 | 9 | 523 | 284394.72 | 284394.72 | 0.00 | 0.00 |
| 11 | EK | Emirates | 11 | SGHA-2024-01011 | Expired | 2024-01-01 | 2025-12-31 | 22 | 1333 | 677936.07 | 614084.42 | 63851.65 | 63851.65 |
| 5 | FR | Ryanair | 17 | SGHA-2026-01017 | Active | 2026-01-01 | 2027-12-31 | 10 | 576 | 447866.24 | 370904.50 | 76961.74 | 37098.33 |
| 5 | FR | Ryanair | 5 | SGHA-2024-01005 | Expired | 2024-01-01 | 2025-12-31 | 24 | 1455 | 939036.63 | 883516.24 | 55520.39 | 55520.39 |
| 8 | KL | KLM Royal Dutch Airlines | 20 | SGHA-2026-01020 | Active | 2026-01-01 | 2027-12-31 | 9 | 530 | 471749.44 | 412831.52 | 58917.92 | 58917.92 |
| 8 | KL | KLM Royal Dutch Airlines | 8 | SGHA-2024-01008 | Expired | 2024-01-01 | 2025-12-31 | 24 | 1425 | 1125434.98 | 1079510.76 | 45924.22 | 45924.22 |

### `mv_delay_analytics_summary`

- **Загальна кількість рядків (`COUNT(*)`):** `1726`

| delay_month | airline_iata | airline_name | terminal_code | delay_code | delay_reason | responsible_party | incidents_count | total_delay_minutes | avg_delay_minutes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-01 | AF | Air France | T1 | 39 | Technical ground power / pushback delay | GroundHandler | 2 | 136 | 68.00 |
| 2026-12-01 | PS | Ukraine International Airlines | T2 | 37 | Catering late delivery or loading | ThirdParty | 2 | 132 | 66.00 |
| 2026-12-01 | LH | Lufthansa | T2 | 36 | Fueling / defueling delay | GroundHandler | 2 | 118 | 59.00 |
| 2026-12-01 | LH | Lufthansa | T2 | 51 | Damage during ground operations | GroundHandler | 2 | 108 | 54.00 |
| 2026-12-01 | OS | Austrian Airlines | T1 | 81 | ATFM due to ATC en-route demand | ATC | 2 | 108 | 54.00 |
| 2026-12-01 | AF | Air France | T2 | 39 | Technical ground power / pushback delay | GroundHandler | 2 | 107 | 53.50 |
| 2026-12-01 | TK | Turkish Airlines | T1 | 39 | Technical ground power / pushback delay | GroundHandler | 2 | 107 | 53.50 |
| 2026-12-01 | EK | Emirates | T1 | 15 | Boarding discrepancy / missing passenger | Airline | 2 | 106 | 53.00 |
| 2026-12-01 | LH | Lufthansa | T2 | 11 | Late check-in / acceptance after deadline | Airline | 2 | 104 | 52.00 |
| 2026-12-01 | PS | Ukraine International Airlines | T2 | 11 | Late check-in / acceptance after deadline | Airline | 2 | 102 | 51.00 |

---

## 4. Збережені процедури (наскрізний сценарій у відкатуваній транзакції `BEGIN ... ROLLBACK`)

| step_no | procedure_name | returned_values | db_verification |
| --- | --- | --- | --- |
| 1 | sp_schedule_turnaround | p_turnaround_id=6001 | flight_turnaround створено (aircraft_id=1) |
| 2 | sp_create_service_order_with_resources | p_service_order_id=30799 | service_order + crew_assignment(emp=20) + equipment_assignment(eq=1) |
| 3 | sp_complete_service_order | p_service_order_id=30799 | status=Completed, engine_hours=0.45 |
| 4 | sp_register_delay_incident | p_incident_id=1801 | auto responsible_party=Airline |
| 5 | sp_generate_invoice_for_contract | p_invoice_id=399 | contract_id=13, lines=97, total_amount=46226.29 |

- **Перевірка відкату (`ROLLBACK`):** у `flight_turnaround` після завершення транзакції залишилось `6000` рядків.
