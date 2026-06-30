import json


def get_profile(profiles, name) -> bool | dict:
    """
    Retrieves a profile from either a JSON file or a dictionary based on the given `profiles` and `name`.

    Args:
        profiles (str | dict): The source of the profiles. It can be either a path to a JSON file or a dictionary.
        name (str): The name of the profile to retrieve.

    Returns:
        bool | dict: The profile if found, or False if there was an error or the profile does not exist.
    """
    try:
        if isinstance(profiles, str):
            f = open(profiles, mode="r")
            profile = json.load(f)["profiles"][name]
            return profile
        elif isinstance(profiles, dict):
            return profiles[name]
        else:
            print('Разрешены типы dict и str')
            return False
    except KeyError as _:
        print("Такого конфига вероятно нет")
        return False

def get_all_profiles(file) -> dict | bool:
    """
    Reads a JSON file and returns all profiles.

    Parameters:
        file (str): The path to the JSON file.

    Returns:
        dict | bool: The profiles dictionary if successful, False otherwise.
    """
    f = open(file, mode="r")
    try: profiles = json.load(f)["profiles"]
    except KeyError as _: print('Нарушена структура файла настроек, переменной profiles не существует'); return False
    return profiles

def get_profiles_names(profiles : dict) -> list:
    """
    Returns a list of keys from the given dictionary representing the names of the profiles.

    Parameters:
        profiles (dict): A dictionary containing the profiles.

    Returns:
        list: A list of strings representing the names of the profiles.
    """
    return list(profiles.keys())


def _validate_values(values) -> bool:
    validations = (
        ("type", int, lambda value: 1 <= value <= 3, "type должен быть числом (1-3) или нулл для использования стандартных значений"),
        ("time_for_row", int, None, "time_for_row должен быть числом (0-...) или нулл для использования стандартных значений"),
        ("spliter", str, None, "spliter должен быть строкой или нулл для использования стандартных значений"),
        ("speed", int, None, "speed должен быть числом (0-...) или нулл для использования стандартных значений"),
        ("font_size", int, None, "font_size должен быть числом (0-...) или нулл для использования стандартных значений"),
    )

    error = False
    for key, expected_type, predicate, message in validations:
        value = values[key]
        if value is None:
            continue
        if not isinstance(value, expected_type) or (predicate is not None and not predicate(value)):
            print(message)
            error = True

    return error


def validate_profile(profile) -> bool | dict:
    """
    Validates a profile dictionary and returns a validated profile dictionary.
    
    Args:
        profile (dict): The profile dictionary to be validated.
        
    Returns:
        bool | dict: If the profile is invalid, returns False. Otherwise, returns a validated profile dictionary.
    """
    required_keys = ("type", "time_for_row", "spliter", "speed", "font_size")
    defaults = {
        "type": 2,
        "time_for_row": 5,
        "spliter": "",
        "speed": 130,
        "font_size": 50,
    }

    try:
        values = {key: profile[key] for key in required_keys}
    except KeyError as e:
        print("В профиле отсутствует параметр (как переменная)", e)
        return False

    for key, value in values.items():
        if value is None or (key == "spliter" and value == ""):
            print(f"[WARN] в профиле отсутствует переменная {key} (как значение)")

    if _validate_values(values):
        print("Произошла ошибка! См. выше")

    return {
        key: values[key] if values[key] is not None else defaults[key]
        for key in required_keys
    }


if __name__ == "__main__":
    print(validate_profile(get_profile(get_all_profiles("./../settings.json"), 'omega')))