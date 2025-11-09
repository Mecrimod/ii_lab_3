import matplotlib.pyplot as plt
from neo4j import GraphDatabase


class IrrigationVisualizer:
    def __init__(self, neo4j_uri, username, password):
        self.driver = GraphDatabase.driver(neo4j_uri, auth=(username, password)) # Подключение к бд

    def plot_fuzzy_sets(self, irrigation_system):
        """Визуализация функций принадлежности"""

        variables = [
            (irrigation_system.soil_moisture, 'Влажность почвы (%)'),
            (irrigation_system.air_temperature, 'Температура воздуха (°C)'),
            (irrigation_system.air_humidity, 'Влажность воздуха (%)'),
            (irrigation_system.season_factor, 'Сезонный фактор'),
            (irrigation_system.irrigation_intensity, 'Интенсивность полива (%)')
        ]

        for i, (var, title) in enumerate(variables):
            var.view()

    def get_decision_history(self):
        """Получение истории решений из Neo4j"""
        with self.driver.session() as session:
            result = session.run("""
                MATCH (d:Decision)
                RETURN d.timestamp as timestamp,
                       d.soil_moisture as soil_moisture,
                       d.air_temperature as air_temperature,
                       d.air_humidity as air_humidity,
                       d.irrigation_intensity as irrigation_intensity
                ORDER BY d.timestamp
            """)

            return list(result)

    def plot_decision_history(self):
        """Визуализация истории принятия решений"""
        decisions = self.get_decision_history()

        if not decisions:
            print("Нет данных для визуализации")
            return

        timestamps = range(len(decisions))
        soil_moisture = [d['soil_moisture'] for d in decisions]
        irrigation = [d['irrigation_intensity'] for d in decisions]
        temperature = [d['air_temperature'] for d in decisions]
        humidity = [d['air_humidity'] for d in decisions]
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 8))

        # График влажности почвы и полива
        ax1.plot(timestamps, soil_moisture, 'b-', label='Влажность почвы', linewidth=2)
        ax1.set_ylabel('Влажность почвы (%)', color='b')
        ax1.tick_params(axis='y', labelcolor='b')
        ax1.grid(True, alpha=0.3)

        ax1_twin = ax1.twinx()
        ax1_twin.plot(timestamps, irrigation, 'r-', label='Интенсивность полива', linewidth=2)
        ax1_twin.set_ylabel('Интенсивность полива (%)', color='r')
        ax1_twin.tick_params(axis='y', labelcolor='r')

        ax1.legend(loc='upper left')
        ax1_twin.legend(loc='upper right')
        ax1.set_title('Динамика влажности почвы и полива')

        # График температуры
        ax2.plot(timestamps, temperature, 'g-', label='Температура воздуха', linewidth=2)
        ax2.set_ylabel('Температура (°C)')
        ax2.set_xlabel('Время (шаги)')
        ax2.grid(True, alpha=0.3)
        ax2.legend()
        ax2.set_title('Динамика температуры воздуха')

        # График влажности
        ax3.plot(timestamps, humidity, 'y-', label='Влажность воздуха', linewidth=2)
        ax3.set_ylabel('Влажность (%)')
        ax3.set_xlabel('Время (шаги)')
        ax3.grid(True, alpha=0.3)
        ax3.legend()
        ax3.set_title('Динамика влажности воздуха')

        plt.tight_layout()
        plt.savefig('decision_history.png')
        plt.show()


# Дополнительный запуск визуализации
if __name__ == "__main__":
    visualizer = IrrigationVisualizer("bolt://localhost:7687", "neo4j", "password")

    from main import VineyardIrrigationSystem, VineyardSimulator
    import time
    from datetime import datetime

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

            time.sleep(0.5)

        visualizer.plot_fuzzy_sets(irrigation_system)
        visualizer.plot_decision_history()

    except Exception as e:
        print(f"Ошибка: {e}")
        print("Убедитесь, что Neo4j запущен и credentials верны")

