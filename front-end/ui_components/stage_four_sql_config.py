from nicegui import ui
from typing import Callable

class StageFour:
    def __init__(self, on_complete: Callable, on_back: Callable):
        ui.label('Stage 4: SQL Gen Config').classes('text-xl font-bold')

        # Placeholder content
        with ui.card().classes('w-full mt-4'):
            ui.select(['model-a', 'model-b'], label='Embedding Model')
            ui.button('Start Embedding')

        with ui.row().classes('w-full justify-end mt-4 gap-2'):
            ui.button('Back', on_click=on_back).props('flat')
            ui.button('Finish & Next', on_click=on_complete).props('color=primary')
