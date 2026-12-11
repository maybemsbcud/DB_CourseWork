# 3 ПОБУДОВА ER-МОДЕЛІ

## 3.1 Бізнес-правила

На основі проведеного аналізу предметного середовища наземного обслуговування повітряних суден в аеропорту сформульовано систему бізнес-правил, які визначають обмеження цілісності, логіку взаємодії об’єктів та правила перевірки коректності даних на рівні бази даних. Кожному правилу присвоєно унікальний ідентифікатор (БП-1 – БП-19) для подальшого трасування в обмеженнях CHECK/UNIQUE, тригерах, збережених процедурах та SQL-запитах:

1. БП-1 (Унікальність ідентифікаторів перевізників і бортів): кожна авіакомпанія (Airline) має унікальні міжнародні коди IATA (2 символи) та ICAO (3 символи), а кожне повітряне судно (Aircraft) – унікальний бортовий реєстраційний номер (RegistrationNumber).
2. БП-2 (Чинність договору наземного обслуговування): авіакомпанія може мати декілька договорів наземного обслуговування (HandlingContract, стандарт IATA SGHA) у різні періоди, але дата завершення дії договору не може передувати даті його початку (ValidTo >= ValidFrom), і на одну дату для однієї авіакомпанії не допускається перетин двох активних договорів.
3. БП-3 (Сумісність повітряного судна та місця стоянки): повітряне судно може бути розміщене лише на стоянці (Stand), максимальна допустима категорія розмаху крил якої (MaxWingspanCategory, коди ICAO A–F) не менша за категорію типу цього судна (AircraftType.WingspanCategory), за умови, що стоянка не перебуває в ремонті.
4. БП-4 (Відсутність конфліктів розкладу на стоянці): на одному місці стоянки (Stand) в один момент часу може обслуговуватися лише одне повітряне судно – часові інтервали перебування (ScheduledArrival–ScheduledDeparture / ActualArrival–ActualDeparture) для активних візитів (FlightTurnaround) на одній стоянці не можуть перетинатися.
5. БП-5 (Коректність часових інтервалів візиту): для кожного візиту рейсу (FlightTurnaround) плановий час відправлення має бути пізнішим за плановий час прибуття (ScheduledDeparture > ScheduledArrival), а фактичний час відправлення – не раніше фактичного прибуття (ActualDeparture >= ActualArrival). Планова тривалість стоянки не повинна бути меншою за мінімальний нормативний час розвороту (AircraftType.MinTurnaroundMin).
6. БП-6 (Структура та виконання нарядів на послуги): у межах одного візиту (FlightTurnaround) може бути створено нуль або більше нарядів (ServiceOrder) на різні види послуг (ServiceType). Кожен наряд формується відповідальним диспетчером (DispatcherId), має додатний обсяг (Quantity > 0) та коректні часові межі (PlannedEnd > PlannedStart, ActualEnd >= ActualStart).
7. БП-7 (Штатні бізнес-ролі та кваліфікації персоналу): кожен працівник (Employee) може мати одну або декілька штатних бізнес-ролей (Role) через таблицю призначень (EmployeeRole). Ці таблиці фіксують виробничу кваліфікацію персоналу в предметній області для перевірки тригерами права конкретного працівника (EmployeeId) виступати диспетчером наряду, інспектором техніки або автором рахунку (окремо від системних ролей підключення СКБД).
8. БП-8 (Контроль чинності та категорії допуску на перон): працівник (Employee) допускається до призначення на виконання наряду (CrewAssignment) лише за умови статусу «Активний», чинного на дату виконання робіт допуску на перон (PermitValidUntil) та відповідності категорії його допуску (PermitCategory) вимогам залученої спецтехніки (EquipmentType.RequiredPermitCategory).
9. БП-9 (Відсутність подвійного залучення персоналу): один працівник не може одночасно виконувати два наряди (CrewAssignment), часові інтервали яких перетинаються.
10. БП-10 (Контроль справності та повірок спецтехніки GSE): одиниця спецтехніки (Equipment) може бути призначена на наряд (EquipmentAssignment) лише за умови статусу «Справна» та наявності чинного позитивного акту технічного огляду або метрологічної повірки (EquipmentInspection.Result = 'Passed' і ValidUntil >= поточної дати).
11. БП-11 (Відсутність конфліктів зайнятості спецтехніки): одна одиниця спецтехніки (Equipment) не може одночасно використовуватися у двох різних нарядах (EquipmentAssignment), інтервали яких (AssignedFrom–AssignedTo) перетинаються.
12. БП-12 (Збереження хронології техоглядів): записи про технічні огляди та калібрування спецтехніки (EquipmentInspection) не замінюють попередні, а утворюють повну історію перевірок із виконанням умови ValidUntil > InspectionDate.
13. БП-13 (Версійність тарифів на послуги): тариф на послугу (ServiceTariff) визначається видом послуги (ServiceType), категорією ПС (WingspanCategory) та періодом дії (ValidFrom–ValidTo). Для однієї комбінації послуги та категорії ПС періоди дії тарифів не перетинаються, а ціна є додатною (UnitPrice > 0).
14. БП-14 (Фіксація затримок та інцидентів): кожна затримка рейсу (DelayIncident) обов’язково прив’язується до візиту (FlightTurnaround), стандартного коду затримки IATA (DelayCode) та працівника, який її зафіксував (ReportedById), і має додатну тривалість (DelayMinutes > 0).
15. БП-15 (Узгодженість інциденту з нарядом): якщо затримка (DelayIncident) пов’язана з конкретним нарядом (ServiceOrderId IS NOT NULL), то цей наряд обов’язково повинен належати тому самому візиту рейсу (ServiceOrder.TurnaroundId = DelayIncident.TurnaroundId).
16. БП-16 (Формування рахунків за договором): рахунок / акт виконаних робіт (Invoice) виставляється на підставі чинного договору (HandlingContract), має унікальний номер (InvoiceNumber), термін оплати не раніше дати виставлення (DueDate >= IssueDate) та загальну суму (TotalAmount), узгоджену із сумою всіх позицій (InvoiceLine).
17. БП-17 (Однократність білінгу наряду та фіксація ціни): до позиції рахунку (InvoiceLine) включається лише наряд (ServiceOrder) зі статусом «Виконано», і кожен наряд може увійти до рахунку не більше одного разу (ServiceOrderId є унікальним). У InvoiceLine фіксуються обсяг (Quantity), застосована ціна (AppliedUnitPrice) з актуального тарифу (TariffId) та сума рядка (LineAmount = Quantity * AppliedUnitPrice), що захищає історичні фінансові документи від подальших змін прайсу.
18. БП-18 (Узгодженість авіакомпанії у рахунку): усі наряди (ServiceOrder), включені до позицій (InvoiceLine) одного рахунку (Invoice), повинні стосуватися повітряних суден тієї самої авіакомпанії, з якою укладено договір (HandlingContract.AirlineId = Aircraft.AirlineId).
19. БП-19 (Узгодженість тарифу позиції рахунку з видом послуги та параметрами наряду): тариф (TariffId), застосований у позиції рахунку (InvoiceLine), повинен належати тому самому виду послуги, що й оплачуваний наряд (ServiceTariff.ServiceTypeId = ServiceOrder.ServiceTypeId), відповідати категорії розмаху крил обслугованого повітряного судна (ServiceTariff.WingspanCategory = AircraftType.WingspanCategory), мати ту саму валюту, що й рахунок (ServiceTariff.Currency = Invoice.Currency), та діяти на дату завершення наряду (ServiceTariff.ValidFrom <= ДатаНаряду <= COALESCE(ServiceTariff.ValidTo, '9999-12-31')).

## 3.2 Вибір сутностей

Для повного відображення предметного середовища без надлишковості даних та аномалій оновлення виділено 24 сутності, логічно згруповані у шість функціональних блоків:
1. Авіакомпанії, договори та повітряний флот: Airline, HandlingContract, AircraftType, Aircraft.
2. Інфраструктура аеропорту та розклад візитів: Terminal, StandType, Stand, FlightTurnaround.
3. Персонал та штатні бізнес-ролі: Role, Employee, EmployeeRole, CrewAssignment.
4. Спецтехніка (GSE) та контроль її справності: EquipmentType, Equipment, EquipmentInspection, EquipmentAssignment.
5. Каталог послуг, тарифікація та операційні наряди: ServiceCategory, ServiceType, ServiceTariff, ServiceOrder.
6. Інциденти, затримки та білінг: DelayCode, DelayIncident, Invoice, InvoiceLine.

Такий поділ забезпечує винесення повторюваних класифікаторів в окремі довідники, збереження повної історії техоглядів спецтехніки та змін тарифів, а також розв’язання всіх зв’язків «багато-до-багатьох» через асоціативні сутності (EmployeeRole, CrewAssignment, EquipmentAssignment). Зведений перелік виділених сутностей, їх призначення та склад атрибутів наведено в таблиці 3.1.

Таблиця 3.1 – Перелік сутностей, їх призначення та основні атрибути

| № | Сутність | Призначення сутності | Атрибути |
|---|---|---|---|
| 1 | Airline | Довідник авіакомпаній-перевізників, що обслуговуються в аеропорту | Id (PK), IataCode, IcaoCode, Name, Country, ContactInfo |
| 2 | HandlingContract | Реєстр договорів наземного обслуговування (IATA SGHA) з авіакомпаніями | Id (PK), AirlineId (FK), ContractNumber, ValidFrom, ValidTo, PaymentTermsDays, Status |
| 3 | AircraftType | Довідник типів ПС із технічними параметрами та кодом категорії ICAO | Id (PK), IcaoCode, ModelName, WingspanCategory, MtowTons, MaxPassengers, MinTurnaroundMin |
| 4 | Aircraft | Реєстр конкретних повітряних суден (бортів) авіакомпаній | Id (PK), AirlineId (FK), AircraftTypeId (FK), RegistrationNumber, ManufactureYear, Status |
| 5 | Terminal | Довідник терміналів та перонних секторів аеропорту | Id (PK), Code, Name, Description |
| 6 | StandType | Довідник типів місць стоянки (контактна, віддалена, вантажна, de-icing) | Id (PK), Name |
| 7 | Stand | Реєстр місць стоянки ПС із технічними обмеженнями та оснащенням | Id (PK), TerminalId (FK), StandTypeId (FK), StandNumber, MaxWingspanCategory, HasFixedPower, HasFuelHydrant, Status |
| 8 | FlightTurnaround | Облік візиту (циклу розвороту) ПС на стоянці між прильотом і вильотом | Id (PK), AircraftId (FK), StandId (FK), ArrivalFlightNumber, DepartureFlightNumber, ScheduledArrival, ActualArrival, ScheduledDeparture, ActualDeparture, FlightCategory, Status |
| 9 | Role | Довідник штатних бізнес-ролей та кваліфікацій персоналу | Id (PK), Name, Description |
| 10 | Employee | Реєстр працівників служби наземного обслуговування та їх допусків на перон | Id (PK), PersonnelNumber, FullName, Position, RampPermitNumber, PermitCategory, PermitValidUntil, Phone, Status |
| 11 | EmployeeRole | Асоціативна сутність зв’язку M:N між працівниками та їхніми ролями | EmployeeId (PK, FK), RoleId (PK, FK) |
| 12 | CrewAssignment | Призначення працівників (бригади) на виконання конкретного наряду | Id (PK), ServiceOrderId (FK), EmployeeId (FK), AssignmentRole, StartedAt, FinishedAt |
| 13 | EquipmentType | Довідник типів наземної спецтехніки GSE та вимог до допуску | Id (PK), Name, RequiredPermitCategory |
| 14 | Equipment | Реєстр конкретних одиниць спецтехніки на балансі аеропорту | Id (PK), EquipmentTypeId (FK), InventoryNumber, Model, ManufactureYear, Status |
| 15 | EquipmentInspection | Хронологія технічних оглядів, повірок та калібрувань спецтехніки | Id (PK), EquipmentId (FK), InspectorId (FK), InspectionDate, ValidUntil, Result, Notes |
| 16 | EquipmentAssignment | Облік залучення одиниць спецтехніки до виконання нарядів | Id (PK), ServiceOrderId (FK), EquipmentId (FK), AssignedFrom, AssignedTo, EngineHoursUsed |
| 17 | ServiceCategory | Довідник категорій послуг (рампові, паливні, пасажирські, технічні, сезонні) | Id (PK), Name |
| 18 | ServiceType | Довідник видів послуг наземного обслуговування та їх нормативів | Id (PK), ServiceCategoryId (FK), Code, Name, MeasurementUnit, StandardDurationMin |
| 19 | ServiceTariff | Історія тарифів на послуги залежно від категорії ПС та періоду дії | Id (PK), ServiceTypeId (FK), WingspanCategory, UnitPrice, Currency, ValidFrom, ValidTo |
| 20 | ServiceOrder | Наряд на виконання конкретної послуги в межах візиту ПС | Id (PK), TurnaroundId (FK), ServiceTypeId (FK), DispatcherId (FK), PlannedStart, PlannedEnd, ActualStart, ActualEnd, Quantity, Status, Notes |
| 21 | DelayCode | Довідник стандартних кодів затримок рейсів за класифікацією IATA | Id (PK), IataCode, Name, DefaultResponsibleParty |
| 22 | DelayIncident | Журнал затримок та інцидентів під час наземного обслуговування | Id (PK), TurnaroundId (FK), ServiceOrderId (FK), DelayCodeId (FK), ReportedById (FK), DelayMinutes, ResponsibleParty, ReportedAt, Description |
| 23 | Invoice | Рахунок / акт виконаних робіт за наземне обслуговування за договором | Id (PK), ContractId (FK), IssuedById (FK), InvoiceNumber, IssueDate, DueDate, TotalAmount, Currency, Status |
| 24 | InvoiceLine | Деталізація позицій рахунку з прив’язкою до виконаного наряду і тарифу | Id (PK), InvoiceId (FK), ServiceOrderId (FK), TariffId (FK), Quantity, AppliedUnitPrice, LineAmount |

## 3.3 Набори атрибутів сутностей та зв’язки між ними

### Детальна характеристика атрибутів за функціональними блоками

Блок 1 (Флот і договори):
- Сутність Airline містить унікальний ключ Id, міжнародні коди IataCode та IcaoCode, повну назву Name, країну реєстрації Country та контактні реквізити ContactInfo.
- Сутність HandlingContract описує договір із прив’язкою до авіакомпанії (AirlineId), містить унікальний номер ContractNumber, період чинності (ValidFrom, ValidTo), строк відстрочки оплати у днях (PaymentTermsDays) та статус (Status).
- Сутність AircraftType фіксує код ICAO (IcaoCode), модель (ModelName), категорію розмаху крил (WingspanCategory, A–F), максимальну злітну масу (MtowTons), пасажиромісткість (MaxPassengers) та мінімальний час розвороту (MinTurnaroundMin).
- Сутність Aircraft ідентифікує конкретний борт через RegistrationNumber, рік випуску (ManufactureYear), статус експлуатації (Status) та зв’язки AirlineId і AircraftTypeId.

Блок 2 (Інфраструктура та візити):
- Сутності-довідники Terminal (Code, Name, Description) і StandType (Name) класифікують інфраструктуру перону.
- Сутність Stand зберігає номер стоянки (StandNumber), належність до терміналу (TerminalId) і типу (StandTypeId), максимально допустиму категорію ПС (MaxWingspanCategory), ознаки наявності стаціонарного живлення (HasFixedPower) та гідрантної заправки (HasFuelHydrant), а також поточний статус (Status).
- Сутність FlightTurnaround є центральним операційним об’єктом: поєднує борт (AircraftId) і стоянку (StandId, необов’язково на етапі попереднього планування), номери рейсів прильоту та вильоту (ArrivalFlightNumber, DepartureFlightNumber), планові й фактичні мітки часу (ScheduledArrival, ActualArrival, ScheduledDeparture, ActualDeparture), категорію рейсу (FlightCategory) та статус (Status).

Блок 3 (Персонал та штатні бізнес-ролі):
- Сутності Role (Name, Description), Employee (PersonnelNumber, FullName, Position, RampPermitNumber, PermitCategory, PermitValidUntil, Phone, Status) та проміжна сутність EmployeeRole (EmployeeId, RoleId) фіксують кадровий склад, категорії допуску до перону й спецтехніки та виробничі повноваження персоналу.
- Сутність CrewAssignment фіксує участь працівника (EmployeeId) у виконанні наряду (ServiceOrderId), його роль у бригаді (AssignmentRole) та фактичний інтервал роботи (StartedAt, FinishedAt).

Блок 4 (Спецтехніка GSE):
- Сутність EquipmentType описує категорію спецтехніки (Name) і необхідну категорію допуску водія (RequiredPermitCategory), що звіряється з полем Employee.PermitCategory.
- Сутність Equipment містить інвентарний номер (InventoryNumber), модель (Model), рік випуску (ManufactureYear), статус (Status) та тип (EquipmentTypeId).
- Сутність EquipmentInspection веде повну історію перевірок кожної одиниці техніки (EquipmentId) відповідальним інспектором (InspectorId), зберігаючи дату огляду (InspectionDate), строк дії сертифіката (ValidUntil), результат (Result) та примітки (Notes).
- Сутність EquipmentAssignment фіксує закріплення спецтехніки (EquipmentId) за нарядом (ServiceOrderId), часові межі використання (AssignedFrom, AssignedTo) та напрацювання у мотогодинах (EngineHoursUsed).

Блок 5 (Послуги, тарифи та наряди):
- Сутності ServiceCategory (Name) та ServiceType (ServiceCategoryId, Code, Name, MeasurementUnit, StandardDurationMin) формують структурований каталог послуг.
- Сутність ServiceTariff забезпечує історичність цін (UnitPrice, Currency) у розрізі послуги (ServiceTypeId), категорії ПС (WingspanCategory) та часового періоду (ValidFrom, ValidTo).
- Сутність ServiceOrder описує конкретне завдання на послугу (ServiceTypeId) для візиту (TurnaroundId), створене диспетчером (DispatcherId), із плановими й фактичними часами (PlannedStart, PlannedEnd, ActualStart, ActualEnd), обсягом (Quantity), статусом (Status) і примітками (Notes).

Блок 6 (Інциденти та білінг):
- Сутність DelayCode містить код IATA (IataCode), найменування причини (Name) та типову відповідальну сторону (DefaultResponsibleParty).
- Сутність DelayIncident фіксує затримку візиту (TurnaroundId) із необов’язковою прив’язкою до наряду (ServiceOrderId), кодом затримки (DelayCodeId), автором запису (ReportedById), тривалістю (DelayMinutes), винною стороною (ResponsibleParty), часом реєстрації (ReportedAt) та описом (Description).
- Сутність Invoice формує рахунок за договором (ContractId) та відповідальним менеджером (IssuedById), містить номер (InvoiceNumber), дати виставлення й оплати (IssueDate, DueDate), суму (TotalAmount), валюту (Currency) і статус (Status).
- Сутність InvoiceLine деталізує позиції рахунку (InvoiceId), зв’язуючи виконаний наряд (ServiceOrderId, унікальний зв’язок 1:0..1) та застосований тариф (TariffId) із фіксацією обсягу (Quantity), ціни (AppliedUnitPrice) та вартості рядка (LineAmount).

### Структурні зв’язки між сутностями

Спроектована модель містить 30 структурних зв’язків, що повністю охоплюють визначені бізнес-правила та відповідають вимогам третьої нормальної форми (3НФ): усі атрибути атомарні (1НФ), неключові поля повністю залежать від первинних ключів (2НФ), транзитивні залежності усунено (зокрема Invoice посилається на HandlingContract без дублювання AirlineId). Збереження AppliedUnitPrice у InvoiceLine є обґрунтованим фінансовим знімком на момент білінгу (БП-17), тоді як обчислювані поля LineAmount та Invoice.TotalAmount представляють контрольовану денормалізацію для прискорення фінансової звітності: на етапі фізичної реалізації в PostgreSQL поле LineAmount реалізується як генерований стовпець (GENERATED ALWAYS AS (Quantity * AppliedUnitPrice) STORED), а узгодженість Invoice.TotalAmount автоматично підтримується тригером при зміні позицій рахунку. Повний перелік зв’язків наведено в таблиці 3.2.

Таблиця 3.2 – Структурні зв’язки між сутностями ER-моделі

| № | Зв’язок (Батьківська → Дочірня) | Кардинальність | Бізнес-правила | Змістовний опис зв’язку |
|---|---|---|---|---|
| 1 | Airline → HandlingContract | 1 : 0..N | БП-1, БП-2 | Одна авіакомпанія може мати декілька договорів обслуговування в різні періоди |
| 2 | Airline → Aircraft | 1 : 0..N | БП-1 | Одна авіакомпанія експлуатує багато повітряних суден (бортів) |
| 3 | AircraftType → Aircraft | 1 : 0..N | БП-3 | До одного типу ПС належить багато конкретних бортів |
| 4 | Terminal → Stand | 1 : 1..N | БП-3 | Кожен термінал/сектор містить одне або більше місць стоянки |
| 5 | StandType → Stand | 1 : 0..N | БП-3 | До одного типу стоянки належить багато конкретних місць стоянки |
| 6 | Aircraft → FlightTurnaround | 1 : 0..N | БП-5 | Одне повітряне судно виконує багато візитів в аеропорту |
| 7 | Stand → FlightTurnaround | 0..1 : 0..N | БП-3, БП-4 | На стоянці послідовно обслуговуються рейси; на етапі попереднього планування стоянка може бути ще не призначена |
| 8 | Role → EmployeeRole | 1 : 0..N | БП-7 | Одна штатна роль може бути призначена багатьом працівникам |
| 9 | Employee → EmployeeRole | 1 : 1..N | БП-7 | Кожен працівник має одну або декілька штатних ролей у системі |
| 10 | ServiceOrder → CrewAssignment | 1 : 0..N | БП-8, БП-9 | До одного наряду може бути залучено декілька працівників (бригаду) |
| 11 | Employee → CrewAssignment | 1 : 0..N | БП-8, БП-9 | Один працівник бере участь у виконанні багатьох нарядів |
| 12 | EquipmentType → Equipment | 1 : 0..N | БП-10 | До одного типу спецтехніки належить багато одиниць GSE |
| 13 | Equipment → EquipmentInspection | 1 : 0..N | БП-10, БП-12 | Одна одиниця спецтехніки має хронологію з багатьох техоглядів/повірок |
| 14 | Employee → EquipmentInspection | 1 : 0..N | БП-7, БП-12 | Один інженер-інспектор проводить багато перевірок спецтехніки |
| 15 | ServiceOrder → EquipmentAssignment | 1 : 0..N | БП-10, БП-11 | Для виконання наряду може залучатися одна або більше одиниць техніки |
| 16 | Equipment → EquipmentAssignment | 1 : 0..N | БП-10, БП-11 | Одна одиниця спецтехніки послідовно використовується у багатьох нарядах |
| 17 | ServiceCategory → ServiceType | 1 : 1..N | БП-6 | Одна категорія об’єднує один або більше видів послуг |
| 18 | ServiceType → ServiceTariff | 1 : 1..N | БП-13 | Для одного виду послуги зберігається історія тарифів за категоріями ПС |
| 19 | FlightTurnaround → ServiceOrder | 1 : 0..N | БП-6 | У межах одного візиту рейсу створюється багато нарядів на послуги |
| 20 | ServiceType → ServiceOrder | 1 : 0..N | БП-6 | Один вид послуги замовляється у багатьох нарядах для різних рейсів |
| 21 | Employee → ServiceOrder | 1 : 0..N | БП-6, БП-7 | Один диспетчер формує та координує багато нарядів |
| 22 | FlightTurnaround → DelayIncident | 1 : 0..N | БП-14 | Під час візиту може статися нуль або більше затримок/інцидентів |
| 23 | ServiceOrder → DelayIncident | 0..1 : 0..N | БП-15 | Інцидент може бути необов’язково прив’язаний до конкретного наряду |
| 24 | DelayCode → DelayIncident | 1 : 0..N | БП-14 | Один код IATA використовується для класифікації багатьох інцидентів |
| 25 | Employee → DelayIncident | 1 : 0..N | БП-14 | Один працівник може зафіксувати багато повідомлень про затримки |
| 26 | HandlingContract → Invoice | 1 : 0..N | БП-16, БП-18 | За одним договором виставляється багато рахунків за різні періоди/рейси |
| 27 | Employee → Invoice | 1 : 0..N | БП-7, БП-16 | Один менеджер з білінгу оформлює багато рахунків |
| 28 | Invoice → InvoiceLine | 1 : 1..N | БП-16 | Один рахунок містить одну або більше деталізованих позицій |
| 29 | ServiceOrder → InvoiceLine | 1 : 0..1 | БП-17, БП-19 | Один виконаний наряд включається максимум в одну позицію рахунку |
| 30 | ServiceTariff → InvoiceLine | 1 : 0..N | БП-13, БП-17, БП-19 | Один тариф може застосовуватися у багатьох позиціях рахунків |

## 3.4 Графічне подання ER-моделі

Для графічного відображення спроєктованої моделі обрано нотацію Crow’s Foot («вороняча лапка» / нотація Мартіна) у середовищі Draw.io (diagrams.net), оскільки вона чітко й наочно передає як максимальну кардинальність («один» / «багато»), так і обов’язковість участі сутностей у зв’язку («нуль» / «один»), а також дозволяє зручно відображати первинні (PK) та зовнішні (FK) ключі.

З метою забезпечення високої читабельності 24 сутності на діаграмі скомпоновано в чотири вертикальні колонки за напрямом потоку даних зліва направо:
1. Нормативно-довідковий шар (ліва колонка): класифікатори авіакомпаній, типів ПС, інфраструктури, категорій послуг, типів GSE та штатних ролей.
2. Шар ресурсів, флоту та договорів (друга колонка): договори, конкретні борти, стоянки, тарифи, спецтехніка та персонал із ролями.
3. Операційне ядро (третя колонка): візити ПС (FlightTurnaround), наряди (ServiceOrder), призначення бригад і техніки, журнал техоглядів.
4. Шар контролю якості та білінгу (права колонка): рахунки (Invoice), позиції рахунків (InvoiceLine), довідник кодів та журнал інцидентів затримок (DelayIncident).

На зв’язках від сутності Employee додатково нанесено підписи виробничих ролей (формує, перевіряє, виконує, фіксує, виставляє) для однозначного розрізнення функціональних гілок. Графічне зображення побудованої ER-моделі наведено на рисунку 3.1.

![Концептуально-логічна ER-діаграма бази даних наземного обслуговування повітряних суден в аеропорту](../diagrams/er_model.png)

Рисунок 3.1 – ER-діаграма бази даних наземного обслуговування повітряних суден в аеропорту (нотація Crow’s Foot)

## 3.5 Модель користувачів бази даних

Згідно з вимогами багатокористувальницького режиму доступу та принципом найменших привілеїв (Principle of Least Privilege) розроблено модель системних ролей доступу на рівні СКБД PostgreSQL (CREATE ROLE / GRANT). На відміну від таблиць Role та EmployeeRole, які зберігають штатні бізнес-кваліфікації працівників усередині даних предметної області для валідації документів тригерами, системні ролі СКБД визначають права підключень користувачів на виконання SQL-операцій із таблицями та представленнями. Модель включає 5 системних ролей:

1. Адміністратор БД (db_admin) – забезпечує повне адміністрування бази даних: керування структурою таблиць, індексами, тригерами, процедурами, резервним копіюванням та обліковими записами користувачів (ALL PRIVILEGES).
2. Диспетчер наземного обслуговування (handling_dispatcher) – здійснює оперативне планування візитів ПС (FlightTurnaround), розподіл стоянок (Stand), формування нарядів (ServiceOrder), призначення бригад (CrewAssignment) і спецтехніки (EquipmentAssignment), а також реєстрацію інцидентів (DelayIncident). Не має доступу до фінансових документів та видалення історичних записів.
3. Бригадир перону / Інженер GSE (ramp_supervisor) – контролює фактичне виконання нарядів на пероні, оновлює фактичні мітки часу та статуси робіт, оновлює поточний стан одиниць спецтехніки (Equipment), реєструє акти техоглядів (EquipmentInspection) і затримки (DelayIncident), маючи лише право читання класифікатора типів техніки (EquipmentType). Право видалення даних (DELETE) для цієї ролі повністю заблоковано.
4. Менеджер з білінгу (billing_manager) – супроводжує довідник авіакомпаній (Airline), договори (HandlingContract), каталог послуг і тарифів (ServiceCategory, ServiceType, ServiceTariff), а також формує та контролює оплату рахунків (Invoice, InvoiceLine) на підставі перегляду виконаних нарядів.
5. Аналітик / Аудитор (analytics_viewer) – отримує доступ виключно на читання (SELECT) операційних даних та аналітичних представлень (VIEW) для формування звітності щодо затримок, виконання SLA, завантаження стоянок і спецтехніки, без доступу до модифікації даних та таблиць розмежування прав.

Матрицю розподілу прав доступу (SELECT – R, INSERT – C, UPDATE – U, DELETE – D) наведено в таблиці 3.3.

Таблиця 3.3 – Матриця прав доступу ролей користувачів до сутностей бази даних

| Група сутностей / Таблиці | db_admin | handling_dispatcher | ramp_supervisor | billing_manager | analytics_viewer |
|---|---|---|---|---|---|
| Airline, HandlingContract | CRUD | R | – | CRU | R |
| AircraftType, Aircraft | CRUD | R | R | R | R |
| Terminal, StandType | CRUD | R | R | R | R |
| Stand | CRUD | RU | R | R | R |
| FlightTurnaround | CRUD | CRU | RU | R | R |
| Role, Employee, EmployeeRole | CRUD | R | R | R | – |
| ServiceCategory, ServiceType, ServiceTariff | CRUD | R | R | CRU | R |
| ServiceOrder | CRUD | CRU | RU | R | R |
| CrewAssignment, EquipmentAssignment | CRUD | CRU | RU | R | R |
| EquipmentType | CRUD | R | R | R | R |
| Equipment | CRUD | R | RU | R | R |
| EquipmentInspection | CRUD | R | CR | – | R |
| DelayCode | CRUD | R | R | R | R |
| DelayIncident | CRUD | CRU | CR | R | R |
| Invoice, InvoiceLine | CRUD | – | – | CRU | R |

### Висновки до розділу 3

У третьому розділі сформульовано 19 бізнес-правил (БП-1 – БП-19), що формалізують технологічні, безпекові та фінансові обмеження наземного обслуговування повітряних суден. На їх основі спроєктовано концептуально-логічну ER-модель, яка містить 24 сутності та 30 структурних зв’язків, приведених до третьої нормальної форми. Графічну діаграму виконано в нотації Crow’s Foot із чітким розмежуванням функціональних шарів та підписами ролей зв’язків, а також розроблено 5-рольову модель системного доступу користувачів із матрицею привілеїв. Побудована модель повністю задовольняє вимоги предметного середовища та забезпечує надійний фундамент для переходу до реляційної схеми й фізичної реалізації в СКБД PostgreSQL.
