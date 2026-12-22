"""Консольная версия HerPill для защиты: темы 1 и 2 четверти в одном файле.

Запуск:  python demo.py

1 четверть: алгоритм KNN (классификация) и то, как он обучается.
2 четверть: if / elif / else, циклы for и while, списки, ввод и вывод.
"""
import csv
from pathlib import Path

from herpill.drugs import BY_ID, DRUGS
from herpill.knn import UNKNOWN, KNNClassifier, distance, features, normalise
from herpill.matcher import load_model
from herpill.rules import check_combination

DATA_FILE = Path(__file__).resolve().parent / "data" / "drug_names.csv"


def read_examples(part):
    """Прочитать из файла одну часть данных и вернуть два списка: названия и ответы."""
    names, labels = [], []
    with DATA_FILE.open(encoding="utf-8") as file:
        for row in csv.DictReader(file):          # for: проходим по каждой строке файла
            if row["split"] == part:
                names.append(row["text"])
                labels.append(row["label"])
    return names, labels


def title(label):
    """Код лекарства -> понятное название."""
    if label == UNKNOWN:
        return "другое лекарство"
    return BY_ID[label].name


def ask_number(question, low, high):
    """Спрашивать, пока не введут целое число от low до high.

    while, а не for: мы не знаем заранее, сколько раз человек ошибётся.
    """
    while True:
        answer = input(question).strip()
        if not answer.isdecimal():
            print("  Нужно ввести целое число.")
        elif not low <= int(answer) <= high:
            print(f"  Число должно быть от {low} до {high}.")
        else:
            return int(answer)


def recognise():
    """Классификация: какое лекарство написано, даже если есть ошибки."""
    text = input("Название с упаковки (можно с ошибкой): ")
    if len(normalise(text)) < 3:
        print("  Слишком короткое название, нужно хотя бы 3 буквы.")
        return

    model = load_model()[0]
    train_names, _ = read_examples("train")
    distances = []                                # список пар (расстояние, номер примера)
    for number in range(len(train_names)):        # for: число примеров известно
        pieces, _ = model.examples[number]
        distances.append((distance(features(text), pieces), number))
    distances.sort()

    print("  Самые похожие примеры из обучающих данных:")
    for gap, number in distances[:3]:
        print(f"    {train_names[number]:22} расстояние {gap:.2f}  ->  {title(model.examples[number][1])}")

    label, _ = model.predict(text)
    if label != UNKNOWN:
        print(f"  Ответ модели: {title(label)}. Сравните с упаковкой!")
    elif distances[0][0] > model.threshold:
        print(f"  Ответ модели: не знаю. Ближайший пример дальше порога {model.threshold}.")
    else:
        print("  Ответ модели: это другое лекарство, его нет в нашей базе.")


def check_list():
    """Собрать список лекарств и проверить каждую пару."""
    print("Лекарства в базе:")
    for number, drug in enumerate(DRUGS, start=1):
        print(f"  {number}. {drug.name}")

    chosen = []
    while len(chosen) < len(DRUGS):               # while: человек сам решает, когда закончить
        number = ask_number("Номер лекарства (0 - закончить): ", 0, len(DRUGS))
        if number == 0:
            break
        drug_id = DRUGS[number - 1].id
        if drug_id in chosen:
            print("  Это лекарство уже в списке.")
        else:
            chosen.append(drug_id)

    flags = check_combination(chosen)["flags"]
    if len(flags) == 0:
        print("  Проверять нечего: добавьте хотя бы два лекарства.")
        return
    for flag in flags:
        if flag["level"] == "important":
            mark = "!!! ВАЖНО"
        elif flag["level"] == "discuss":
            mark = " !  ОБСУДИТЬ С ВРАЧОМ"
        elif flag["level"] == "none":
            mark = " +  ЗНАЧИМЫХ ВЗАИМОДЕЙСТВИЙ НЕ НАЙДЕНО"
        else:
            mark = " ?  НЕТ ДАННЫХ (это не значит, что риска нет)"
        print(f"  {mark}: {flag['title']}")
    print("  Это информация, а не медицинский совет. Спросите врача или фармацевта.")


def show_learning():
    """Показать обучение: чем больше примеров запомнила модель, тем лучше она отвечает."""
    names, labels = read_examples("train")
    check_names, check_labels = read_examples("validation")   # этих написаний модель не видела
    settings = load_model()[0]
    print(f"  Примеров для обучения: {len(names)}, для проверки: {len(check_names)}")
    for percent in [10, 25, 50, 100]:
        step = 100 // percent                     # 25 % -> берём каждый четвёртый пример
        model = KNNClassifier(settings.k, settings.threshold).fit(names[::step], labels[::step])
        correct = 0
        for name, label in zip(check_names, check_labels):
            if model.predict(name)[0] == label:
                correct += 1
        accuracy = correct / len(check_names) * 100
        print(f"  Обучили на {len(names[::step]):3} примерах -> верных ответов {accuracy:.1f} %")


def main():
    print("HerPill: помощник по безопасности лекарств для женщин")
    while True:                                   # меню работает, пока не выберут 0
        print("\n1 - узнать лекарство по названию (KNN)\n2 - проверить сочетание лекарств"
              "\n3 - показать, как обучается модель\n0 - выход")
        choice = ask_number("Ваш выбор: ", 0, 3)
        if choice == 1:
            recognise()
        elif choice == 2:
            check_list()
        elif choice == 3:
            show_learning()
        else:
            print("До свидания!")
            break


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nПрограмма остановлена.")
