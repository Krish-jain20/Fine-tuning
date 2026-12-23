# Where the fine-tuned model fails

These are 20 of its 288 failures on the test set, drawn at random so that none were picked to look
good or bad. Each was read and grouped by its main cause. With only 20, the group sizes are a rough
guide, not a measurement. The data is in [`results/final/failures.json`](../results/final/failures.json).

## Uses a column that isn't in that table (7)

**What are the first names of every student who has a cat or dog as a pet?** (`pets_1`, `dev-00058`)  
The column is PetType, but the model wrote pet_type. It also wrote 'Cat' and 'Dog', while the database stores 'cat' and 'dog'.

```sql
-- Model
SELECT DISTINCT T1.Fname FROM Student AS T1 JOIN Has_Pet AS T2 ON T1.StuID = T2.StuID JOIN Pets AS T3 ON T2.PetID = T3.PetID WHERE T3.pet_type = "Cat" OR T3.pet_type = "Dog"
-- Reference
SELECT DISTINCT T1.Fname FROM student AS T1 JOIN has_pet AS T2 ON T1.stuid = T2.stuid JOIN pets AS T3 ON T3.petid = T2.petid WHERE T3.pettype = 'cat' OR T3.pettype = 'dog'
```

**What are the students' first names who have both cats and dogs as pets?** (`pets_1`, `dev-00060`)  
The column is PetType, but the model wrote pet_type. The rest of the query is right.

```sql
-- Model
SELECT DISTINCT T1.Fname FROM Student AS T1 JOIN Has_Pet AS T2 ON T1.StuID = T2.StuID JOIN Pets AS T3 ON T2.PetID = T3.PetID WHERE T3.pet_type = "cat" INTERSECT SELECT DISTINCT T1.Fname FROM Student AS T1 JOIN Has_Pet AS T2 ON T1.StuID = T2.StuID JOIN Pets AS T3 ON T2.PetID = T3.PetID WHERE T3.pet_type = "dog"
-- Reference
SELECT T1.Fname FROM student AS T1 JOIN has_pet AS T2 ON T1.stuid = T2.stuid JOIN pets AS T3 ON T3.petid = T2.petid WHERE T3.pettype = 'cat' INTERSECT SELECT T1.Fname FROM student AS T1 JOIN has_pet AS T2 ON T1.stuid = T2.stuid JOIN pets AS T3 ON T3.petid = T2.petid WHERE T3.pettype = 'dog'
```

**What is the largest amount of horsepower for the models with 3 cylinders and what make is it?** (`car_1`, `dev-00132`)  
Joined on cars_data.MakeId, but that table calls it Id. The database doesn't declare this link, so the schema text doesn't show it.

```sql
-- Model
SELECT max(T1.Horsepower) , T2.Make FROM cars_data AS T1 JOIN car_names AS T2 ON T1.MakeId = T2.MakeId WHERE T1.Cylinders = 3
-- Reference
SELECT T2.horsepower , T1.Make FROM CAR_NAMES AS T1 JOIN CARS_DATA AS T2 ON T1.MakeId = T2.Id WHERE T2.cylinders = 3 ORDER BY T2.horsepower DESC LIMIT 1;
```

**What is the average edispl for all volvos?** (`car_1`, `dev-00138`)  
The same missing link in the car database. The model also added a join to the makers that the question doesn't need.

```sql
-- Model
SELECT avg(T1.Edispl) FROM cars_data AS T1 JOIN car_names AS T2 ON T1.MakeId = T2.MakeId JOIN model_list AS T3 ON T3.Model = T2.Model WHERE T3.Maker = "Volvo"
-- Reference
SELECT avg(T2.edispl) FROM CAR_NAMES AS T1 JOIN CARS_DATA AS T2 ON T1.MakeId = T2.Id WHERE T1.Model = 'volvo';
```

**For all of the 4 cylinder cars, which model has the most horsepower?** (`car_1`, `dev-00166`)  
The same missing link in the car database. With Id in place of MakeId, the query is right.

```sql
-- Model
SELECT T2.Model FROM cars_data AS T1 JOIN car_names AS T2 ON T1.MakeId = T2.MakeId WHERE T1.Cylinders = 4 ORDER BY T1.Horsepower DESC LIMIT 1
-- Reference
SELECT T1.Model FROM CAR_NAMES AS T1 JOIN CARS_DATA AS T2 ON T1.MakeId = T2.Id WHERE T2.Cylinders = 4 ORDER BY T2.horsepower DESC LIMIT 1;
```

**What is the name of the winner with the most rank points who participated in the Australian Open tournament?** (`wta_1`, `dev-00466`)  
Took winner_rank_points from the players table, but it is in matches.

```sql
-- Model
SELECT T1.winner_name FROM matches AS T1 JOIN players AS T2 ON T1.winner_id = T2.player_id WHERE T1.tourney_name = 'Australian Open' ORDER BY T2.winner_rank_points DESC LIMIT 1
-- Reference
SELECT winner_name FROM matches WHERE tourney_name = 'Australian Open' ORDER BY winner_rank_points DESC LIMIT 1
```

**Find the program which most number of students are enrolled in. List both the id and the summary.** (`student_transcripts_tracking`, `dev-00539`)  
Joined student_enrolment_courses instead of student_enrolment, which holds the degree program.

```sql
-- Model
SELECT T1.degree_program_id , T1.degree_summary_name FROM degree_programs AS T1 JOIN student_enrolment_courses AS T2 ON T1.degree_program_id = T2.degree_program_id GROUP BY T1.degree_program_id ORDER BY count(*) DESC LIMIT 1
-- Reference
SELECT T1.degree_program_id , T1.degree_summary_name FROM Degree_Programs AS T1 JOIN Student_Enrolment AS T2 ON T1.degree_program_id = T2.degree_program_id GROUP BY T1.degree_program_id ORDER BY count(*) DESC LIMIT 1
```

## Guesses a stored value it can't see (5)

**What major is every student who does not own a cat as a pet, and also how old are they?** (`pets_1`, `dev-00062`)  
Searched for 'Cat', but the database stores 'cat'. The prompt shows no stored values.

```sql
-- Model
SELECT major , age FROM student WHERE StuID NOT IN (SELECT StuID FROM has_pet WHERE PetID IN (SELECT PetID FROM Pets WHERE PetType = 'Cat'))
-- Reference
SELECT major , age FROM student WHERE stuid NOT IN (SELECT T1.stuid FROM student AS T1 JOIN has_pet AS T2 ON T1.stuid = T2.stuid JOIN pets AS T3 ON T3.petid = T2.petid WHERE T3.pettype = 'cat')
```

**Find the id of students who do not have a cat pet.** (`pets_1`, `dev-00063`)  
Searched for 'Cat', but the database stores 'cat'. This is the same mistake as in the question above.

```sql
-- Model
SELECT StuID FROM Student EXCEPT SELECT StuID FROM Has_Pet WHERE PetID IN (SELECT PetID FROM Pets WHERE PetType = 'Cat')
-- Reference
SELECT stuid FROM student EXCEPT SELECT T1.stuid FROM student AS T1 JOIN has_pet AS T2 ON T1.stuid = T2.stuid JOIN pets AS T3 ON T3.petid = T2.petid WHERE T3.pettype = 'cat'
```

**How many different winners both participated in the WTA Championships and were left handed?** (`wta_1`, `dev-00485`)  
Searched for hand = 'left', but the database stores 'L'.

```sql
-- Model
SELECT count(DISTINCT T1.winner_name) FROM matches AS T1 JOIN players AS T2 ON T1.winner_id = T2.player_id WHERE T2.hand = 'left' AND T1.tourney_name = 'WTA Championships'
-- Reference
SELECT count(DISTINCT winner_name) FROM matches WHERE tourney_name = 'WTA Championships' AND winner_hand = 'L'
```

**What are the country codes for countries that do not speak English?** (`world_1`, `dev-00778`)  
Searched for 'english', but the database stores 'English'. It also counted six countries that have no language listed, which the reference leaves out.

```sql
-- Model
SELECT code FROM country WHERE code NOT IN (SELECT countrycode FROM countrylanguage WHERE language = 'english')
-- Reference
SELECT CountryCode FROM countrylanguage EXCEPT SELECT CountryCode FROM countrylanguage WHERE LANGUAGE = "English"
```

**What are the names of properties that are either houses or apartments with more than 1 room?** (`real_estate_properties`, `dev-01033`)  
Looked for "House" in the descriptions, which say "House, Bungalow, etc.". The plain word is in the type code.

```sql
-- Model
SELECT T1.property_name FROM Properties AS T1 JOIN Ref_Property_Types AS T2 ON T1.property_type_code = T2.property_type_code WHERE T2.property_type_description = "House" OR T2.property_type_description = "Apartment" AND T1.room_count > 1
-- Reference
SELECT property_name FROM Properties WHERE property_type_code = "House" UNION SELECT property_name FROM Properties WHERE property_type_code = "Apartment" AND room_count > 1
```

## Misses part of the question (4)

**In which years cars were produced weighing no less than 3000 and no more than 4000 ?** (`car_1`, `dev-00153`)  
Listed a year once for every car instead of once each. Adding DISTINCT fixes it.

```sql
-- Model
SELECT YEAR FROM cars_data WHERE Weight BETWEEN 3000 AND 4000
-- Reference
select distinct year from cars_data where weight between 3000 and 4000;
```

**What is the best rank of losers across all matches?** (`wta_1`, `dev-00440`)  
The best rank is 1, the lowest number. The model took the highest.

```sql
-- Model
SELECT max(loser_rank) FROM matches
-- Reference
SELECT min(loser_rank) FROM matches
```

**Find the id, last name and cell phone of the professionals who live in the state of Indiana or have performed more than two treatments.** (`dog_kennels`, `dev-00923`)  
The question says "or", but the query requires both conditions.

```sql
-- Model
SELECT T1.professional_id , T1.last_name , T1.cell_number FROM Professionals AS T1 JOIN Treatments AS T2 ON T1.professional_id = T2.professional_id WHERE T1.state = "Indiana" GROUP BY T1.professional_id HAVING count(*) > 2
-- Reference
SELECT professional_id , last_name , cell_number FROM Professionals WHERE state = 'Indiana' UNION SELECT T1.professional_id , T1.last_name , T1.cell_number FROM Professionals AS T1 JOIN Treatments AS T2 ON T1.professional_id = T2.professional_id GROUP BY T1.professional_id HAVING count(*) > 2
```

**How much does the most recent treatment cost?** (`dog_kennels`, `dev-00976`)  
Returned the most expensive treatment instead of the most recent one.

```sql
-- Model
SELECT max(cost_of_treatment) FROM treatments
-- Reference
SELECT cost_of_treatment FROM Treatments ORDER BY date_of_treatment DESC LIMIT 1
```

## The question or the reference is debatable (4)

**What is the airport code of the airport with the most flights?** (`flight_2`, `dev-00226`)  
The reference returns nothing, because airport codes in one table start with a space. The model counted departures but not arrivals, so it is incomplete too.

```sql
-- Model
SELECT SourceAirport FROM flights GROUP BY SourceAirport ORDER BY count(*) DESC LIMIT 1
-- Reference
SELECT T1.AirportCode FROM AIRPORTS AS T1 JOIN FLIGHTS AS T2 ON T1.AirportCode = T2.DestAirport OR T1.AirportCode = T2.SourceAirport GROUP BY T1.AirportCode ORDER BY count(*) DESC LIMIT 1
```

**What are the first names of all players, and their total ranking points?** (`wta_1`, `dev-00472`)  
The reference adds together all players who share a first name. The model gave one total for each player.

```sql
-- Model
SELECT T1.first_name , sum(T2.ranking_points) FROM players AS T1 JOIN rankings AS T2 ON T1.player_id = T2.player_id GROUP BY T1.player_id
-- Reference
SELECT sum(ranking_points) , T1.first_name FROM players AS T1 JOIN rankings AS T2 ON T1.player_id = T2.player_id GROUP BY T1.first_name
```

**What is the ship id and name that caused most total injuries?** (`battle_death`, `dev-00500`)  
The question asks for the most injuries, but the reference counts records. The model added up the injuries, which fits the question better.

```sql
-- Model
SELECT caused_by_ship_id , name FROM ship AS T1 JOIN death AS T2 ON T1.id = T2.caused_by_ship_id GROUP BY T2.caused_by_ship_id ORDER BY sum(T2.injured) DESC LIMIT 1
-- Reference
SELECT T2.id , T2.name FROM death AS T1 JOIN ship AS t2 ON T1.caused_by_ship_id = T2.id GROUP BY T2.id ORDER BY count(*) DESC LIMIT 1
```

**Which African countries have a smaller population than that of any country in Asia?** (`world_1`, `dev-00775`)  
"Smaller than any country in Asia" can mean smaller than all of them or smaller than at least one. The reference chose the first meaning and the model the second.

```sql
-- Model
SELECT name FROM country WHERE continent = 'Africa' AND population < (SELECT max(population) FROM country WHERE continent = 'Asia')
-- Reference
SELECT Name FROM country WHERE Continent = "Africa" AND population < (SELECT min(population) FROM country WHERE Continent = "Asia")
```
