from nicegui import ui, app
from api_calls import get_hardware_info, get_available_models
import asyncio

# --- Import Components ---
# Make sure you have an empty __init__.py file in the components directory
from components.model_selection_step import ModelSelectionStep
from components.descr_prompt_selector import DescrPromptSelector
from components.descr_config_submission_step import DescrConfigSubmissionStep

# --- Main UI Page ---
@ui.page('/')
async def main_page():
    # Wait for the client to connect to initialize storage.
    await ui.context.client.connected()

    # --- UI Layout ---
    ui.page_title('SQL Weaver')
    with ui.header().classes('bg-slate-800 text-white items-center'):
        ui.label('SQL Weaver').classes('text-2xl font-bold')

    with ui.column().classes('w-full max-w-4xl mx-auto p-4 items-center'):
        with ui.stepper().props('vertical').classes('w-full') as stepper:
            
            # --- Step 1: Model Selection ---
            with ui.step('Choose Model'):
                # This container will be populated by the load_page_data function
                model_selection_container = ui.column().classes('w-full')
                with ui.stepper_navigation():
                    # Get a reference to the 'Next' button to pass to the component
                    step1_next_button = ui.button('Next', on_click=stepper.next)

            # --- Step 2: Prompt Selection ---
            with ui.step('Description Generation Prompt'):
                ui.label('Select a prompt for description generation.').classes('text-lg font-semibold')
                ui.label().bind_text_from(
                    app.storage.client, 'selected_prompt_id',
                    lambda id: f'Currently Selected ID: {id if id is not None else "None"}'
                ).classes('mt-4 text-lg font-bold')
                await DescrPromptSelector.create()
                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)
                    ui.button('Previous', on_click=stepper.previous)

            # --- Step 3: Submission ---
            with ui.step('Submit Description Generation Configuration'):
                DescrConfigSubmissionStep() 
                with ui.stepper_navigation():
                    # The 'Next' button here might lead to a final summary page or just be removed
                    # ui.button('Next', on_click=stepper.next) 
                    ui.button('Previous', on_click=stepper.previous)

    # --- Data Loading Function ---
    async def load_page_data():
        """Fetches data and populates the model selection step."""
        with model_selection_container:
            with ui.row().classes('items-center'):
                ui.spinner(size='lg', color='gray-600')
                ui.label("Loading models and hardware info...")
        
        # Fetch all data concurrently
        hw_limits, models = await asyncio.gather(
            get_hardware_info(),
            get_available_models()
        )
        
        # Store hardware info
        app.storage.client.update(hw_limits)

        # Clear the spinner and instantiate the component with the fetched data
        model_selection_container.clear()
        with model_selection_container:
            ModelSelectionStep(
                hw_info=hw_limits, 
                available_models=models,
                next_button=step1_next_button 
            )

    # Load the dynamic data when the page is ready.
    await load_page_data()

ui.run()