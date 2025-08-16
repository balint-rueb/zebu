from nicegui import ui
import asyncio
from api_calls import *
# --- UI Code ---

# Set the page title and favicon
ui.page_title('SQL Weaver')
with ui.header().classes('bg-slate-800 text-white items-center justify-between'):
    ui.label('SQL Weaver').classes('text-2xl font-bold')

# Main content container
with ui.column().classes('w-full max-w-4xl mx-auto p-4 items-center'):

    # 1. Animated Introduction Text
    intro_text_content = "Welcome to SQL Weaver. This tool helps you harness the power of Large Language Models to automatically generate insightful descriptions and precise SQL queries from your database schemas."
    intro_label = ui.label('').classes('text-2xl text-center font-serif mb-8 transition-opacity duration-500 opacity-0')

    async def animate_intro_text():
        """Animates the introduction text by revealing it character by character."""
        intro_label.classes('opacity-100') # Fade in the container
        for char in intro_text_content:
            intro_label.text += char
            await asyncio.sleep(0.03) # Adjust speed of typing here

    # 2. Main Stepper for the UI flow
    with ui.stepper().props('vertical').classes('w-full') as stepper:
        # --- Step 1: Model Selection ---
        with ui.step('Choose Model'):
            ui.label('Select a Large Language Model for generation.').classes('text-lg font-semibold')
            ui.label('Your choice will influence the quality of generated descriptions and SQL queries.').classes('text-sm text-gray-500 mb-4')

            # Display Hardware Limits
            with ui.card().classes('w-full bg-blue-100 border-l-4 border-blue-500 mb-6'):
                with ui.card_section():
                    ui.label('Detected Hardware Configuration').classes('font-bold text-blue-800')
                    # This spinner will show while waiting for the backend call
                    with ui.row().classes('items-center') as hw_info_row:
                        ui.spinner(size='md', color='blue-800')
                        ui.label('Fetching hardware limits...').classes('ml-2 text-blue-700')

            # Model Selection Cards
            model_cards_container = ui.grid(columns=4).classes('w-full gap-4')
            selected_model_label = ui.label('No model selected.').classes('mt-4 text-center w-full font-semibold')

            def select_model(model_name: str):
                """Updates the UI when a model card is clicked."""
                for card in model_cards_container.default_slot.children:
                    card.classes(remove='ring-2 ring-blue-500', add='shadow-md')
                
                # Find the clicked card and highlight it
                clicked_card = next((c for c in model_cards_container.default_slot.children if c.id == model_name), None)
                if clicked_card:
                    clicked_card.classes(remove='shadow-md', add='ring-2 ring-blue-500')
                
                selected_model_label.text = f'Selected Model: {model_name.replace("_", " ").title()}'
                ui.notify(f'You selected {model_name.replace("_", " ").title()}')


            # Advanced Configuration Section
            with ui.expansion('Advanced Configuration', icon='settings').classes('w-full mt-6 border rounded-lg'):
                with ui.card().classes('w-full'):
                    with ui.card_section():
                        ui.number(label='Temperature', value=0.7, min=0, max=2, step=0.1, format='%.1f').props('dense')
                        ui.number(label='Top P', value=0.9, min=0, max=1, step=0.05, format='%.2f').props('dense')
                        ui.number(label='Max Tokens', value=2048, step=128).props('dense')
                        ui.select(['json', 'text'], label='Response Format', value='json').props('dense')

            with ui.stepper_navigation():
                ui.button('Next', on_click=stepper.next)

        # --- Step 2: (Placeholder) ---
        with ui.step('Database Schema'):
            ui.label('This is where the database schema upload/connection will go.')
            with ui.stepper_navigation():
                ui.button('Next', on_click=stepper.next)
                ui.button('Back', on_click=stepper.previous).props('flat')

        # --- Step 3: (Placeholder) ---
        with ui.step('Generate'):
            ui.label('This is where the generation process and results will be shown.')
            with ui.stepper_navigation():
                ui.button('Finish', on_click=lambda: ui.notify('Finished!'))
                ui.button('Back', on_click=stepper.previous).props('flat')


async def on_page_load():
    """Function to run when the page is loaded."""
    # Start the intro text animation
    await animate_intro_text()

    # Fetch and display hardware limits
    hw_limits = await get_hardware_limits()
    hw_info_row.clear()
    with hw_info_row:
        ui.icon('memory', size='md', color='blue-800')
        ui.label(f"VRAM: {hw_limits['vram']}").classes('ml-2 text-blue-700')
        ui.icon('storage', size='md', color='blue-800').classes('ml-4')
        ui.label(f"Storage: {hw_limits['storage']}").classes('ml-2 text-blue-700')
    ui.label(hw_limits['recommendation']).classes('text-sm text-blue-600 mt-2').move(hw_info_row.parent)


    # Fetch and create model cards
    models = await get_available_models()
    with model_cards_container:
        for model in models:
            with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center').on('click', lambda m=model['id']: select_model(m)) as card:
                card.id = model['id'] # Assign an ID for highlighting
                ui.image(model['logo']).classes('w-16 h-16')
                ui.label(model['name']).classes('font-bold mt-2')
        
        # Add the custom Ollama model card
        with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center').on('click', lambda: select_model('custom_ollama')) as card:
            card.id = 'custom_ollama'
            ui.icon('add_circle', size='xl', color='gray-600')
            ui.label('Custom Ollama Model').classes('font-bold mt-2 text-center')
            ui.tooltip('Choose any model from Ollama. Warning: Ensure it fits within your hardware limits.').classes('bg-amber-600')


# Register the on_page_load function to be called when the UI is ready
ui.on_startup(on_page_load)

# Run the UI
ui.run()
