import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl
import random
import time
from datetime import datetime
from neo4j import GraphDatabase


class VineyardIrrigationSystem:
    def __init__(self, neo4j_uri, username, password):
        self.driver = GraphDatabase.driver(neo4j_uri, auth=(username, password))# подключение к бд
        self.setup_fuzzy_system()
        self.setup_ontology()

    def setup_fuzzy_system(self):
        # Входные переменные
        self.soil_moisture = ctrl.Antecedent(np.arange(0, 101, 1), 'soil_moisture')
        self.air_temperature = ctrl.Antecedent(np.arange(0, 41, 1), 'air_temperature')
        self.air_humidity = ctrl.Antecedent(np.arange(0, 101, 1), 'air_humidity')
        self.season_factor = ctrl.Antecedent(np.arange(0, 1.1, 0.1), 'season_factor')

        # Выходная переменная
        self.irrigation_intensity = ctrl.Consequent(np.arange(0, 101, 1), 'irrigation_intensity')

        # Функции принадлежности для влажности почвы ( треугольные )
        self.soil_moisture['dry'] = fuzz.trimf(self.soil_moisture.universe, [0, 0, 30])
        self.soil_moisture['optimal'] = fuzz.trimf(self.soil_moisture.universe, [20, 50, 80])
        self.soil_moisture['wet'] = fuzz.trimf(self.soil_moisture.universe, [60, 100, 100])

        # для температуры воздуха
        self.air_temperature['cold'] = fuzz.trimf(self.air_temperature.universe, [0, 0, 20])
        self.air_temperature['warm'] = fuzz.trimf(self.air_temperature.universe, [15, 25, 35])
        self.air_temperature['hot'] = fuzz.trimf(self.air_temperature.universe, [30, 40, 40])

        # для влажности воздуха
        self.air_humidity['low'] = fuzz.trimf(self.air_humidity.universe, [0, 0, 50])
        self.air_humidity['medium'] = fuzz.trimf(self.air_humidity.universe, [30, 60, 90])
        self.air_humidity['high'] = fuzz.trimf(self.air_humidity.universe, [70, 100, 100])

        # для сезонного фактора
        self.season_factor['winter'] = fuzz.trimf(self.season_factor.universe, [0, 0, 0.3])
        self.season_factor['spring'] = fuzz.trimf(self.season_factor.universe, [0.2, 0.4, 0.6])
        self.season_factor['summer'] = fuzz.trimf(self.season_factor.universe, [0.5, 0.8, 1.0])
        self.season_factor['autumn'] = fuzz.trimf(self.season_factor.universe, [0.4, 0.6, 0.8])

        # для интенсивности полива
        self.irrigation_intensity['none'] = fuzz.trimf(self.irrigation_intensity.universe, [0, 0, 20])
        self.irrigation_intensity['low'] = fuzz.trimf(self.irrigation_intensity.universe, [10, 30, 50])
        self.irrigation_intensity['medium'] = fuzz.trimf(self.irrigation_intensity.universe, [40, 60, 80])
        self.irrigation_intensity['high'] = fuzz.trimf(self.irrigation_intensity.universe, [70, 90, 100])

    def setup_ontology(self):
        """Создание онтологии"""
        with self.driver.session() as session:
            # Очистка базы данных
            session.run("MATCH (n) DETACH DELETE n")

            # Создание онтологии
            session.run("""
                CREATE 
                // Основные сущности
                (vineyard:Vineyard {name: 'Main Vineyard'}),
                (sensor:Sensor {type: 'Soil Moisture Sensor'}),
                (actuator:Actuator {type: 'Irrigation Valve'}),

                // Параметры среды
                (soil:Parameter {name: 'Soil Moisture', unit: '%'}),
                (temp:Parameter {name: 'Air Temperature', unit: 'C'}),
                (humidity:Parameter {name: 'Air Humidity', unit: '%'}),
                (season:Parameter {name: 'Season Factor', unit: 'coefficient'}),

                // Действия
                (irrigation:Action {name: 'Irrigation'}),
                (monitoring:Action {name: 'Monitoring'}),

                // Связи
                (sensor)-[:MEASURES]->(soil),
                (sensor)-[:MEASURES]->(temp),
                (sensor)-[:MEASURES]->(humidity),
                (actuator)-[:PERFORMS]->(irrigation),
                (vineyard)-[:HAS_SENSOR]->(sensor),
                (vineyard)-[:HAS_ACTUATOR]->(actuator)
            """)

    def add_rule(self, rule_name, conditions, action):
        """Добавление правила в базу знаний"""
        with self.driver.session() as session:
            session.run("""
                CREATE (rule:Rule {name: $rule_name, action: $action})
                WITH rule
                UNWIND $conditions AS condition
                CREATE (cond:Condition {parameter: condition.param, value: condition.value, fuzzy_term: condition.term})
                CREATE (rule)-[:HAS_CONDITION]->(cond)
            """, rule_name=rule_name, conditions=conditions, action=action)

    def load_rules(self):
        """Загрузка правил управления поливом"""
        rules = [
            {
                "name": "Rule1 - Very Dry Soil",
                "conditions": [
                    {"param": "soil_moisture", "value": "dry", "term": "dry"}
                ],
                "action": "high"
            },
            {
                "name": "Rule2 - Optimal Soil Moisture",
                "conditions": [
                    {"param": "soil_moisture", "value": "optimal", "term": "optimal"}
                ],
                "action": "medium"
            },
            {
                "name": "Rule3 - Wet Soil",
                "conditions": [
                    {"param": "soil_moisture", "value": "wet", "term": "wet"}
                ],
                "action": "none"
            },

            # Правила с учетом температуры
            {
                "name": "Rule4 - Hot Weather Dry Soil",
                "conditions": [
                    {"param": "soil_moisture", "value": "dry", "term": "dry"},
                    {"param": "air_temperature", "value": "hot", "term": "hot"}
                ],
                "action": "high"
            },
            {
                "name": "Rule5 - Cold Weather",
                "conditions": [
                    {"param": "air_temperature", "value": "cold", "term": "cold"}
                ],
                "action": "none"
            },
            {
                "name": "Rule2 - Warm and Optimal Moisture",
                "conditions": [
                    {"param": "soil_moisture", "value": "optimal", "term": "optimal"},
                    {"param": "air_temperature", "value": "warm", "term": "warm"}
                ],
                "action": "medium"
            },
            # Правила с учетом влажности воздуха
            {
                "name": "Rule6 - High Humidity",
                "conditions": [
                    {"param": "air_humidity", "value": "high", "term": "high"},
                    {"param": "soil_moisture", "value": "optimal", "term": "optimal"}
                ],
                "action": "low"
            },
            {
                "name": "Rule7 - Low Humidity Dry Soil",
                "conditions": [
                    {"param": "air_humidity", "value": "low", "term": "low"},
                    {"param": "soil_moisture", "value": "dry", "term": "dry"}
                ],
                "action": "high"
            },

            # Сезонные правила
            {
                "name": "Rule8 - Winter Season",
                "conditions": [
                    {"param": "season_factor", "value": "winter", "term": "winter"}
                ],
                "action": "none"
            },
            {
                "name": "Rule9 - Summer Season Dry Soil",
                "conditions": [
                    {"param": "season_factor", "value": "summer", "term": "summer"},
                    {"param": "soil_moisture", "value": "dry", "term": "dry"}
                ],
                "action": "high"
            },
            {
                "name": "Rule3 - Summer High Humidity",
                "conditions": [
                    {"param": "season_factor", "value": "summer", "term": "summer"},
                    {"param": "air_humidity", "value": "high", "term": "high"}
                ],
                "action": "low"
            }
        ]

        for rule in rules:
            self.add_rule(rule["name"], rule["conditions"], rule["action"])

    def get_rules(self):
        """Получение всех правил из базы данных"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (rule:Rule)-[:HAS_CONDITION]->(cond:Condition)
                RETURN rule.name as rule_name, 
                       collect({param: cond.parameter, term: cond.fuzzy_term}) as conditions,
                       rule.action as action
            """)
            return [{"name": record["rule_name"],
                     "conditions": record["conditions"],
                     "action": record["action"]}
                    for record in result]

    def create_fuzzy_controller(self):
        """Создание нечеткого контроллера на основе правил из базы"""
        rules = self.get_rules()
        control_rules = []

        for rule in rules:
            conditions = []
            for cond in rule["conditions"]:
                param = cond["param"]
                term = cond["term"]

                if param == 'soil_moisture':# каждые условия в обьекты
                    conditions.append(self.soil_moisture[term])
                elif param == 'air_temperature':
                    conditions.append(self.air_temperature[term])
                elif param == 'air_humidity':
                    conditions.append(self.air_humidity[term])
                elif param == 'season_factor':
                    conditions.append(self.season_factor[term])

            action_term = rule["action"] # если действие

            if len(conditions) == 1: #правила
                control_rules.append(ctrl.Rule(conditions[0], self.irrigation_intensity[action_term]))
            elif len(conditions) == 2:
                control_rules.append(ctrl.Rule(conditions[0] & conditions[1], self.irrigation_intensity[action_term]))
            elif len(conditions) == 3: # запас для действия по 3м условиям
                control_rules.append(
                    ctrl.Rule(conditions[0] & conditions[1] & conditions[2], self.irrigation_intensity[action_term]))

        self.irrigation_ctrl = ctrl.ControlSystem(control_rules)
        self.irrigation_simulation = ctrl.ControlSystemSimulation(self.irrigation_ctrl)

    def calculate_irrigation(self, soil_moisture, air_temperature, air_humidity, season_factor):
        """Расчет интенсивности полива на основе нечеткой логики"""
        self.irrigation_simulation.input['soil_moisture'] = soil_moisture
        self.irrigation_simulation.input['air_temperature'] = air_temperature
        self.irrigation_simulation.input['air_humidity'] = air_humidity
        self.irrigation_simulation.input['season_factor'] = season_factor

        try:
            self.irrigation_simulation.compute()
            return self.irrigation_simulation.output['irrigation_intensity']
        except:
            return 0

    def log_decision(self, inputs, output):
        """Логирование решения в Neo4j"""
        with self.driver.session() as session:
            session.run("""
                CREATE (decision:Decision {
                    timestamp: $timestamp,
                    soil_moisture: $soil_moisture,
                    air_temperature: $air_temperature, 
                    air_humidity: $air_humidity,
                    season_factor: $season_factor,
                    irrigation_intensity: $irrigation_intensity
                })
            """, timestamp=datetime.now().isoformat(),
                        soil_moisture=inputs['soil_moisture'],
                        air_temperature=inputs['air_temperature'],
                        air_humidity=inputs['air_humidity'],
                        season_factor=inputs['season_factor'],
                        irrigation_intensity=output)


class VineyardSimulator:
    """Симулятор виноградника"""

    def __init__(self):
        self.soil_moisture = 50.0
        self.air_temperature = 20.0
        self.air_humidity = 60.0
        self.season_factor = 0.5  # 0-зима, 1-лето
        self.water_used = 0.0

    def update_environment(self):
        """Обновление состояния окружающей среды"""
        # Случайные изменения параметров
        self.soil_moisture += random.uniform(-5, 2)
        self.soil_moisture = max(0, min(100, self.soil_moisture)) #ограничение пределов

        self.air_temperature += random.uniform(-2, 2)
        self.air_temperature = max(0, min(40, self.air_temperature))

        self.air_humidity += random.uniform(-10, 10)
        self.air_humidity = max(0, min(100, self.air_humidity))

        # Сезонные изменения
        self.season_factor = 0.3 + 0.4 * (1 + np.sin(time.time() / 10000))
        self.season_factor = max(0, min(1, self.season_factor))

    def apply_irrigation(self, intensity):
        """Применение полива"""
        if intensity > 0:
            moisture_increase = intensity * 0.1
            self.soil_moisture += moisture_increase
            self.soil_moisture = min(100, self.soil_moisture)
            self.water_used += intensity * 0.01

        # Испарение от сухости и температуры
        evaporation = (self.air_temperature / 40) * (1 - self.air_humidity / 100) * 2
        self.soil_moisture -= evaporation
        self.soil_moisture = max(0, self.soil_moisture)

    def get_sensor_data(self):
        """Получение данных с датчиков"""
        return {
            'soil_moisture': self.soil_moisture,
            'air_temperature': self.air_temperature,
            'air_humidity': self.air_humidity,
            'season_factor': self.season_factor
        }


def main():
    # Настройка подключения к Neo4j
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_USER = "neo4j"
    NEO4J_PASSWORD = "password"

    try:
        # Инициализация системы
        irrigation_system = VineyardIrrigationSystem(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
        irrigation_system.load_rules()
        irrigation_system.create_fuzzy_controller()

        # Инициализация симулятора
        simulator = VineyardSimulator()

        print("Система управления поливом виноградника запущена")
        print("=" * 50)

        # Основной цикл симуляции
        for step in range(100):
            print(f"\nШаг {step + 1}:")

            # Обновление состояния симулятора
            simulator.update_environment()
            sensor_data = simulator.get_sensor_data()

            # Расчет интенсивности полива
            irrigation_intensity = irrigation_system.calculate_irrigation(
                sensor_data['soil_moisture'],
                sensor_data['air_temperature'],
                sensor_data['air_humidity'],
                sensor_data['season_factor']
            )

            # Применение полива
            simulator.apply_irrigation(irrigation_intensity)

            # Логирование решения
            irrigation_system.log_decision(sensor_data, irrigation_intensity)

            # Вывод информации
            print(f"Влажность почвы: {sensor_data['soil_moisture']:.1f}%")
            print(f"Температура воздуха: {sensor_data['air_temperature']:.1f}°C")
            print(f"Влажность воздуха: {sensor_data['air_humidity']:.1f}%")
            print(f"Сезонный фактор: {sensor_data['season_factor']:.2f}")
            print(f"Интенсивность полива: {irrigation_intensity:.1f}%")
            print(f"Всего использовано воды: {simulator.water_used:.2f} л")

            time.sleep(1)

    except Exception as e:
        print(f"Ошибка: {e}")
        print("Убедитесь, что Neo4j запущен и credentials верны")


if __name__ == "__main__":
    main()