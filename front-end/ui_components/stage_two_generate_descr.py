from nicegui import ui
from typing import Callable

class StageTwo:
    def __init__(self, on_complete: Callable, on_back: Callable):
        ui.label('Stage 2: Generate Descriptions').classes('text-xl font-bold')
        ui.label('This is where the UI for triggering and monitoring description generation will go.')
        
        # Placeholder content
        with ui.card().classes('w-full mt-4'):
            ui.label('Description Generation Controls')
            ui.button('Start Generation')

        with ui.row().classes('w-full justify-end mt-4 gap-2'):
            ui.button('Back', on_click=on_back).props('flat')
            ui.button('Finish & Next', on_click=on_complete).props('color=primary')
