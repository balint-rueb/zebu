from nicegui import ui, app
from api_calls import get_hardware_info, get_available_models,submit_descr_gen_config
import asyncio
from components.descr_gen_config import DescrGenConfigUI
from components.descr_prompt_selector import PromptSelector

# --- Main UI Page ---
@ui.page('/')
async def main_page():
    # Wait for the client to connect to initialize storage.
    await ui.context.client.connected()

    # --- UI Element and State Initialization ---
    # Define UI containers and state variables in the main page scope
    # so they can be accessed by nested functions.
    model_cards = {}
    model_input = None # Placeholder for the custom model input field

    # ### REFINED select_model FUNCTION ###
    # This function now correctly handles all selection and highlighting logic.
    def select_model(selection_key: str):
        # Un-highlight all cards to reset the state.
        for card in model_cards.values():
            card.classes(remove='ring-2 ring-blue-500', add='shadow-md')

        card_to_highlight_key = selection_key
        model_name_to_set = selection_key

        # If the user is interacting with the custom model card...
        if selection_key == 'custom_ollama':
            card_to_highlight_key = 'custom_ollama'
            # ...the model name we save is the text from the input field.
            model_name_to_set = model_input.value if model_input else ''
        
        # Update client storage with the final, correct model name.
        app.storage.client['model_name'] = model_name_to_set

        # Highlight the appropriate card.
        if card_to_highlight_key in model_cards:
            model_cards[card_to_highlight_key].classes(remove='shadow-md', add='ring-2 ring-blue-500')

        # Update the label to show the current selection.
        selected_model_label.text = f'Selected Model: {app.storage.client.get("model_name", "None")}'

    async def load_page_data():
        # Show spinners while loading
        hw_info_row_1.clear()
        hw_info_row_2.clear()
        hw_info_row_3.clear()
        model_cards_container.clear()
        with hw_info_row_1:
            ui.spinner(size='md', color='blue-800')
            ui.label('Fetching hardware limits...').classes('ml-2 text-blue-700')
        with model_cards_container:
            ui.spinner(size='lg', color='gray-600')

        # Fetch hardware data and update UI
        hw_limits = await get_hardware_info()
        #add hw info to storage
        app.storage.client["cpu_type"] = hw_limits["cpu_type"]
        app.storage.client["cpu_cores"] = hw_limits["cpu_cores"]
        app.storage.client["total_physical_ram_mb"] = hw_limits["total_physical_ram_mb"]
        app.storage.client["cpu_architecture"] = hw_limits["cpu_architecture"]
        app.storage.client["available_physical_ram_mb"] = hw_limits["available_physical_ram_mb"]
        hw_info_row_1.clear()
        hw_info_row_2.clear()
        hw_info_row_3.clear()
        markdown_content_1 = f"**CPU Model:** {hw_limits['cpu_type']}, **Cores:** {hw_limits['cpu_cores']}"
        markdown_content_2 = f"**Total RAM:** {hw_limits['total_physical_ram_mb']} MB"
        markdown_content_3 = f"**Available RAM:** {hw_limits['available_physical_ram_mb']} MB"

        with hw_info_row_1:
            ui.icon('memory', size='md', color='blue-800')
            ui.markdown(markdown_content_1).classes('ml-2 text-blue-700')
        with hw_info_row_2:
            ui.icon('storage', size='md', color='blue-800')
            ui.markdown(markdown_content_2).classes('ml-2 text-blue-700')
        with hw_info_row_3:
            ui.icon('check_circle', size='md', color='blue-800')
            ui.markdown(markdown_content_3).classes('ml-2 text-blue-700')
        hw_card_recommendation_area.clear()
        with hw_card_recommendation_area:
            ui.label(hw_limits['recommendation']).classes('text-sm text-blue-600')


        # Fetch model data and build the cards
        models = await get_available_models()
        model_cards_container.clear()
        with model_cards_container:
            # Create cards for pre-defined models
            for model in models:
                with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center').on('click', lambda m=model['name']: select_model(m)) as card:
                    model_cards[model['name']] = card
                    with ui.column().classes('items-center p-4'):
                        ui.label(model['name']).classes('font-bold text-lg')
                        ui.separator().classes('my-2')
                        ui.label(f"Parameters: {model['details']['parameter_size']}").classes('text-sm text-gray-500')
            
            # ### CORRECTED CUSTOM MODEL CARD ###
            # It now uses a static key 'custom_ollama' for consistent identification.
            with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center').on('click', lambda: select_model('custom_ollama')) as card:
                model_cards['custom_ollama'] = card
                with ui.column().classes('items-center p-4 w-full'):
                    ui.label('Custom Ollama Model').classes('font-bold text-lg text-center')
                    ui.markdown('Find names on [Ollama Library](https://ollama.com/library).') \
                        .classes('text-xs text-gray-500 text-center -mt-1')
                    
                    nonlocal model_input
                    model_input = ui.input(placeholder='e.g., llama3:8b') \
                        .classes('w-full mt-2') \
                        .on('change', lambda: select_model('custom_ollama'))
                    
                    with model_input:
                        ui.tooltip('Warning: Ensure the model fits your hardware.').classes('bg-amber-600')
        
        # After cards are built, re-apply the selection highlight if a model was already chosen
        pre_selected_model = app.storage.client.get('model_name')
        if pre_selected_model:
            # Determine which card key corresponds to the selection
            key_to_select = 'custom_ollama' if pre_selected_model not in [m['name'] for m in models] else pre_selected_model
            select_model(key_to_select)


    # --- UI Layout ---
    ui.page_title('SQL Weaver')
    with ui.header().classes('bg-slate-800 text-white items-center'):
        ui.label('SQL Weaver').classes('text-2xl font-bold')

    with ui.column().classes('w-full max-w-4xl mx-auto p-4 items-center'):
        with ui.stepper().props('vertical').classes('w-full') as stepper:
            with ui.step('Choose Model'):
                ui.label('Select a Large Language Model for generation.').classes('text-lg font-semibold')

                with ui.card().classes('w-full bg-blue-100 border-l-4 border-blue-500 mb-6'):
                    with ui.card_section():
                        ui.label('Detected Hardware Configuration').classes('font-bold text-blue-800')
                        with ui.row().classes('items-center mt-2') as hw_info_row_1: pass
                        with ui.row().classes('items-center mt-2') as hw_info_row_2: pass
                        with ui.row().classes('items-center mt-2') as hw_info_row_3: pass
                        with ui.column().classes('mt-2') as hw_card_recommendation_area: pass

                model_cards_container = ui.grid(columns=4).classes('w-full gap-4')
                selected_model_label = ui.label('No model selected.').classes('mt-4 text-center w-full font-semibold text-blue-700')

                DescrGenConfigUI()

                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)

            # ... (Other steps remain the same)
            with ui.step('Description Generation Prompt'):
                ui.label('Select a prompt for description generation.').classes('text-lg font-semibold')
            # A label to show the currently selected ID in real-time
                ui.label().bind_text_from(
                    app.storage.client, 'selected_prompt_id',
                    lambda id: f'Currently Selected ID: {id if id is not None else "None"}'
                    ).classes('mt-4 text-lg font-bold')

                # Await the creation of the component. The page will pause here.
                await PromptSelector.create()

                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)
                    ui.button('Previous', on_click=stepper.previous)

            with ui.step('Submit Description Generation Configuration'):
                async def handle_submit():
                    result_label.set_text('Submitting configuration...')
                    config_id = await submit_descr_gen_config()
                    if config_id is not None and config_id != -1:
                        result_label.set_text(f'✅ Success! Configuration ID: {config_id}')
                        app.storage.client['descr_gen_config_id'] = config_id
                    else:
                        result_label.set_text('❌ Submission failed. Please check the logs.')

                ui.button('Submit Configuration', on_click=handle_submit).classes('mt-4 bg-blue-600 text-white')
                result_label = ui.label('Submission result will appear here.').classes('mt-2')

                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)
                    ui.button('Previous', on_click=stepper.previous)

    # Load all the dynamic data when the page is ready.
    await load_page_data()


ui.run()