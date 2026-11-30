RU_RESPONSES = {
    "alarm_set": "Я распознал запрос на установку будильника.",
    "alarm_query": "Я распознал запрос о будильниках.",
    "alarm_remove": "Я распознал запрос на удаление будильника.",
    "calendar_set": "Я распознал запрос на добавление события в календарь.",
    "calendar_query": "Я распознал запрос о событиях календаря.",
    "calendar_remove": "Я распознал запрос на удаление события.",
    "weather_query": "Я распознал запрос о погоде.",
    "datetime_query": "Я распознал запрос о дате или времени.",
    "play_music": "Я распознал команду включить музыку.",
    "play_radio": "Я распознал команду включить радио.",
    "play_podcasts": "Я распознал запрос на воспроизведение подкаста.",
    "play_audiobook": "Я распознал запрос на воспроизведение аудиокниги.",
    "music_settings": "Я распознал команду управления музыкой.",
    "audio_volume_up": "Я распознал команду увеличить громкость.",
    "audio_volume_down": "Я распознал команду уменьшить громкость.",
    "audio_volume_mute": "Я распознал команду выключить звук.",
    "email_sendemail": "Я распознал запрос на отправку письма.",
    "email_query": "Я распознал запрос о электронной почте.",
    "email_addcontact": "Я распознал запрос на добавление контакта.",
    "email_querycontact": "Я распознал запрос на поиск контакта.",
    "transport_taxi": "Я распознал запрос на заказ такси.",
    "transport_ticket": "Я распознал запрос о транспортном билете.",
    "transport_query": "Я распознал запрос о транспорте.",
    "cooking_recipe": "Я распознал запрос рецепта.",
    "recommendation_movies": "Я распознал запрос рекомендации фильма.",
    "news_query": "Я распознал запрос последних новостей.",
    "qa_factoid": "Я распознал фактический вопрос.",
    "qa_definition": "Я распознал запрос определения.",
    "general_greet": "Здравствуйте! Рад вас слышать.",
    "general_quirky": "Я распознал общий разговорный запрос.",
    "social_query": "Я распознал запрос, связанный с социальным взаимодействием.",
}

EN_RESPONSES = {
    "alarm_set": "I recognized a request to set an alarm.",
    "alarm_query": "I recognized a question about alarms.",
    "alarm_remove": "I recognized a request to remove an alarm.",
    "calendar_set": "I recognized a request to add a calendar event.",
    "calendar_query": "I recognized a calendar query.",
    "calendar_remove": "I recognized a request to remove a calendar event.",
    "weather_query": "I recognized a weather query.",
    "datetime_query": "I recognized a date or time query.",
    "play_music": "I recognized a command to play music.",
    "play_radio": "I recognized a command to play the radio.",
    "play_podcasts": "I recognized a request to play a podcast.",
    "play_audiobook": "I recognized a request to play an audiobook.",
    "general_greet": "Hello! It is good to hear you.",
}


def response_for(intent: str, language: str, confident: bool = True) -> str:
    english = language == "en"
    if not confident:
        return (
            "I am not confident that I understood the intent. Please rephrase the request."
            if english else
            "Я не уверен, что правильно понял намерение. Пожалуйста, переформулируйте запрос."
        )
    table = EN_RESPONSES if english else RU_RESPONSES
    if intent in table:
        return table[intent]
    readable = intent.replace("_", " ")
    return (
        f"I recognized the intent: {readable}." if english
        else f"Я распознал намерение: {readable}."
    )
