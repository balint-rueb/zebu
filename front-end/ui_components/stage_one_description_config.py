from nicegui import ui, app
import asyncio
from typing import Callable

# Import the original step components that make up this stage
from .model_selection_step import ModelSelectionStep
from .descr_prompt_selector import DescrPromptSelector
from .description_generation_config_submission_step import DescriptionGenerationConfigSubmissionStep
from .description_generation_method_selector import DescriptionGenerationMethodSelector

# Import API calls needed for this stage
from api_calls import get_hardware_info, get_available_models

class StageOne:
    def __init__(self, on_complete: Callable):
        """
        This component encapsulates the entire first stage of the workflow.
        It manages its own vertical stepper.
        :param on_complete: A function to call when this stage is successfully completed.
        """
        self.on_complete = on_complete
        self.container = ui.column().classes('w-full')
        # We start by showing a loading spinner, which will be replaced by the stepper
        with self.container:
            with ui.row().classes('w-full justify-center items-center p-8'):
                ui.spinner(size='lg', color='primary')
                ui.label('Loading Configuration...').classes('ml-4 text-lg')

    async def load_and_build(self):
        """Asynchronously loads data and then builds the stepper UI."""
        hw_limits, models = await asyncio.gather(
            get_hardware_info(),
            get_available_models()
        )
        # Store hardware info in client storage so it's available to other components
        app.storage.client.update(hw_limits)

        # Now that data is loaded, clear the spinner and build the real UI
        self.container.clear()
        with self.container:
            await self._build_ui(hw_limits, models)
            
    async def _build_ui(self, hw_limits: dict, models: list):
        """Constructs the vertical stepper and its child components."""
        with ui.stepper().props('vertical').classes('w-full') as stepper:
            
            # --- Step 1.1: Model Selection ---
            with ui.step('Choose Model'):
                # The 'Next' button is defined here and passed down to the component
                # so the component can enable/disable it based on its internal state.
                with ui.stepper_navigation():
                    next_button = ui.button('Next', on_click=stepper.next)
                
                ModelSelectionStep(
                    hw_info=hw_limits, 
                    available_models=models,
                    next_button=next_button
                )

            # --- Step 1.2: Generation Method Selection ---
            with ui.step('Generation Method'):
                ui.label('Select a method for description generation.').classes('text-lg font-semibold')
                # This label shows the currently selected ID from storage
                ui.label().bind_text_from(
                    app.storage.client, 'description_generation_method_id',
                    lambda id: f'Currently Selected ID: {id if id is not None else "None"}'
                ).classes('mt-4 text-lg font-bold')
                
                # Create the new component
                await DescriptionGenerationMethodSelector.create()
                
                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)
                    ui.button('Previous', on_click=stepper.previous).props('flat')
            # --- Step 1.3: Prompt Selection ---
            with ui.step('Description Generation Prompt'):
                ui.label('Select a prompt for description generation.').classes('text-lg font-semibold')
                ui.label().bind_text_from(
                    app.storage.client, 'selected_prompt_id',
                    lambda id: f'Currently Selected ID: {id if id is not None else "None"}'
                ).classes('mt-4 text-lg font-bold')
                
               
                DescrPromptSelector()
                #await DescrPromptSelector.create()
                
                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)
                    ui.button('Previous', on_click=stepper.previous).props('flat')

            # --- Step 1.3: Submission ---
            with ui.step('Submit Configuration'):
                # We pass our on_complete callback to the submission step.
                # It will be called upon successful submission.
                DescriptionGenerationConfigSubmissionStep(on_success=self.on_complete)
                with ui.stepper_navigation():
                    ui.button('Previous', on_click=stepper.previous).props('flat')
