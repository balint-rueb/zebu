# file: stage_two.py

from nicegui import ui, app
import asyncio
# file: stage_two.py

from nicegui import ui, app
import asyncio
from typing import Callable

# Import the shared/reused step components
from ui_components.model_selection_step import ModelSelectionStep

# Import the NEW step components specific to this stage
from ui_components.sql_prompt_selector import SqlPromptSelector
from ui_components.sql_config_submission_step import SqlConfigSubmissionStep

# Import API calls needed for this stage
from api_calls import get_hardware_info, get_available_models

# Import the shared/reused step components
from ui_components.model_selection_step import ModelSelectionStep

# Import the NEW step components specific to this stage
from ui_components.sql_prompt_selector import SqlPromptSelector
from ui_components.sql_config_submission_step import SqlConfigSubmissionStep

# Import API calls needed for this stage
from api_calls import get_hardware_info, get_available_models

class StageFour:
    def __init__(self, on_complete: Callable, on_back: Callable):
        """
        This component encapsulates the SQL generation configuration stage.
        """
        self.on_complete = on_complete
        self.on_back = on_back
        self.container = ui.column().classes('w-full')
        with self.container:
            with ui.row().classes('w-full justify-center items-center p-8'):
                ui.spinner(size='lg', color='primary')
                ui.label('Loading Configuration...').classes('ml-4 text-lg')

    async def load_and_build(self):
        """Asynchronously loads data and then builds the stepper UI."""
        # This data loading can be shared or refactored if it's identical
        hw_limits, models = await asyncio.gather(
            get_hardware_info(),
            get_available_models()
        )
        app.storage.client.update(hw_limits)

        self.container.clear()
        with self.container:
            await self._build_ui(hw_limits, models)
            
    async def _build_ui(self, hw_limits: dict, models: list):
        """Constructs the vertical stepper for SQL generation."""
        with ui.stepper().props('vertical').classes('w-full') as stepper:
            
            # --- Step 2.1: Model Selection (Reused) ---
            with ui.step('Choose Model'):
                with ui.stepper_navigation():
                    next_button = ui.button('Next', on_click=stepper.next)
                
                # We can reuse ModelSelectionStep directly!
                ModelSelectionStep(
                    hw_info=hw_limits, 
                    available_models=models,
                    next_button=next_button
                )
            
            # --- Step 2.2: SQL Prompt Selection (New) ---
            with ui.step('SQL Generation Prompt'):
                ui.label('Select a prompt for SQL generation.').classes('text-lg font-semibold')
                ui.label().bind_text_from(
                    app.storage.client, 'selected_sql_prompt_id', # New storage key
                    lambda id: f'Currently Selected ID: {id if id is not None else "None"}'
                ).classes('mt-4 text-lg font-bold')
                
                # Using the new SQL-specific prompt selector
                await SqlPromptSelector.create()
                
                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)
                    ui.button('Previous', on_click=stepper.previous).props('flat')


            with ui.step('Submit Configuration'):
                # Using the new SQL-specific submission step
                SqlConfigSubmissionStep(on_success=self.on_complete)
                with ui.stepper_navigation():
                    ui.button('Previous', on_click=stepper.previous).props('flat')
