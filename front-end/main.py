from nicegui import ui
import asyncio
from api_calls import get_hardware_info, get_available_models

# --- Mock API Calls (keep these as global functions) ---
async def get_hardware_info_test():
    """Mock function to simulate fetching hardware info."""
    await asyncio.sleep(0.5) # Increased delay for a more realistic feel
    return {
        'vram': '12 GB',
        'storage': '256 GB Free',
        'recommendation': 'Recommended for models up to 13B parameters.'
    }

async def get_available_models_test():
    """Mock function to simulate fetching available models."""
    await asyncio.sleep(1.0) # Increased delay for a more realistic feel
    return [
        {'id': 'llama3', 'name': 'Llama 3', 'logo': 'https://ollama.com/public/ollama.png'},
        {'id': 'mistral', 'name': 'Mistral', 'logo': 'https://ollama.com/public/mistral.png'},
        {'id': 'gemma', 'name': 'Gemma', 'logo': 'https://ollama.com/public/gemma.png'},
    ]

# --- Main UI Page ---
@ui.page('/')
def main_page():
    # This async function contains the logic to fetch and display dynamic data.
    async def load_page_data():
        # Clear existing content and show spinners
        hw_info_row_1.clear()
        hw_info_row_2.clear()
        model_cards_container.clear()
        with hw_info_row_1:
            ui.spinner(size='md', color='blue-800')
            ui.label('Fetching hardware limits...').classes('ml-2 text-blue-700')
        with model_cards_container:
            ui.spinner(size='lg', color='gray-600')

        # Fetch new data
        hw_limits = await get_hardware_info()
        
        # Update hardware info section
        hw_info_row_1.clear()
        markdown_content_1 = f"""
        **CPU Model:** {hw_limits['cpu_type']}
        **Architecture:** {hw_limits.get('cpu_architecture') or 'N/A'}
        **Cores:** {hw_limits['cpu_cores']}
        """
        markdown_content_2 = f"""
        **Physical RAM:** {hw_limits['physical_ram_mb']} MB
        """
        with hw_info_row_1:
            ui.icon('memory', size='md', color='blue-800')
            ui.markdown(markdown_content_1).classes('ml-2 text-blue-700')
           

        with hw_info_row_2:
            ui.icon('storage', size='md', color='blue-800')
            ui.markdown(markdown_content_2).classes('ml-2 text-blue-700')
        
        # Clear the card's recommendation before adding the new one
        hw_card_recommendation_area.clear()
        with hw_card_recommendation_area:
            ui.label(hw_limits['recommendation']).classes('text-sm text-blue-600')

        # Fetch and update model cards
        models = await get_available_models()
        model_cards_container.clear()
        with model_cards_container:
            for model in models:
                with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center').on('click', lambda m=model['id']: select_model(m)) as card:
                    model_cards[model['id']] = card
                    ui.image(model['logo']).classes('w-16 h-16')
                    ui.label(model['name']).classes('font-bold mt-2')
            
            with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center').on('click', lambda: select_model('custom_ollama')) as card:
                model_cards['custom_ollama'] = card
                ui.icon('add_circle', size='xl', color='gray-600')
                ui.label('Custom Ollama Model').classes('font-bold mt-2 text-center')
                ui.tooltip('Choose any model from Ollama. Warning: Ensure it fits within your hardware limits.').classes('bg-amber-600')
        
        ui.notify('Page data loaded!', color='positive')

    ui.page_title('SQL Weaver')
    # The header no longer contains the button
    with ui.header().classes('bg-slate-800 text-white items-center'):
        ui.label('SQL Weaver').classes('text-2xl font-bold')

    # Main content container
    with ui.column().classes('w-full max-w-4xl mx-auto p-4 items-center'):
        # 1. Main Stepper for the UI flow
        with ui.stepper().props('vertical').classes('w-full') as stepper:
            # --- Step 1: Model Selection ---
            with ui.step('Choose Model'):
                ui.label('Select a Large Language Model for generation.').classes('text-lg font-semibold')
                ui.label('Your choice will influence the quality of generated descriptions and SQL queries.').classes('text-sm text-gray-500 mb-4')

                # The button is now inside this card
                with ui.card().classes('w-full bg-blue-100 border-l-4 border-blue-500 mb-6') as hw_card:
                    with ui.card_section():
                        with ui.row().classes('w-full items-center justify-between'):
                            ui.label('Detected Hardware Configuration').classes('font-bold text-blue-800')
                            ui.button('Detect Hardware', icon='refresh', on_click=load_page_data)

                        with ui.row().classes('items-center mt-2') as hw_info_row_1:
                            ui.label('').classes('text-blue-700')
                        with ui.row().classes('items-center mt-2') as hw_info_row_2:
                            ui.label('Hardware details will appear here.').classes('text-blue-700')
                        with ui.column().classes('mt-2') as hw_card_recommendation_area:
                            pass  # This area will be populated by load_page_data

                model_cards = {}
                model_cards_container = ui.grid(columns=4).classes('w-full gap-4')
                selected_model_label = ui.label('No model selected.').classes('mt-4 text-center w-full font-semibold')

                def select_model(model_name: str):
                    for card in model_cards.values():
                        card.classes(remove='ring-2 ring-blue-500', add='shadow-md')
                    if model_name in model_cards:
                        model_cards[model_name].classes(remove='shadow-md', add='ring-2 ring-blue-500')
                    
                    display_name = model_name.replace("_", " ").title()
                    selected_model_label.text = f'Selected Model: {display_name}'
                    ui.notify(f'You selected {display_name}')

                with ui.expansion('Advanced Configuration', icon='settings').classes('w-full mt-6 border rounded-lg'):
                    with ui.card().classes('w-full'):
                      with ui.card_section():
                          ui.number(label='Temperature', value=0.7, min=0, max=2, step=0.1, format='%.1f').props('dense')
                          ui.number(label='Top P', value=0.9, min=0, max=1, step=0.05, format='%.2f').props('dense')
                          ui.number(label='Max Tokens', value=2048, step=128).props('dense')
                          ui.select(['json', 'text'], label='Response Format', value='json').props('dense')

                with ui.stepper_navigation():
                    ui.button('Next', on_click=stepper.next)

            # --- Steps 2 & 3 (Placeholders) ---
            with ui.step('Database Schema'):
                ui.label('This is where the database schema upload/connection will go.')
                with ui.stepper_navigation():
                  ui.button('Next', on_click=stepper.next)
                  ui.button('Back', on_click=stepper.previous).props('flat')
            
            with ui.step('Generate'):
                ui.label('This is where the generation process and results will be shown.')
                with ui.stepper_navigation():
                  ui.button('Finish', on_click=lambda: ui.notify('Finished!'))
                  ui.button('Back', on_click=stepper.previous).props('flat')

# Run the UI
ui.run()