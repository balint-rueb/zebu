from nicegui import ui, app
from typing import Callable
import asyncio

# Import the high-level stage components
from ui_components.stage_one_descr_config import StageOne
from ui_components.stage_two_generate_descr import StageTwo
from ui_components.stage_three_embedding import StageThree
from ui_components.stage_four_sql_config import StageFour
from ui_components.chat_interface import ChatInterface
import logging

#set log config for all loggers
logging.basicConfig(level=logging.INFO)

# --- Main UI Page ---
@ui.page('/')
async def main_page():
    """
    Sets up the main page with a multi-stage workflow UI using expansion panels.
    """
    await ui.context.client.connected()

    # --- STATE MANAGEMENT ---
    if 'workflow_complete' not in app.storage.client:
        app.storage.client['workflow_complete'] = False

    # --- UI LAYOUT ---
    ui.page_title('Project Zebu')
    with ui.header().classes('bg-slate-800 text-white items-center'):
        ui.label('Project Zebu').classes('text-2xl font-bold')

    # --- Wrapper for the workflow columns with a minimum height ---
    with ui.column().classes('w-full min-h-[50vh]'):
        with ui.row().classes('w-full no-wrap gap-2 p-2'):
            with ui.column().classes('w-1/4'):
            
                # --- Expander for Stage 1 ---
                with ui.expansion(value=True, group="group") as stage1_expander:
                    stage1_expander.classes('w-full')

                    # Use the 'header' slot to define custom content for the header
                    with stage1_expander.add_slot('header'):
                        ui.icon(name = 'source',size='md').classes('mr-2')
                        ui.label('Stage 1: Description Generation Setup').classes('text-xl font-semibold text-black-800')
                    # The on_complete callback will open the next expander
                    stage_one = StageOne(on_complete=lambda: stage2_expander.open())
                    await stage_one.load_and_build()

            with ui.column().classes('w-1/4'):
                # --- Expander for Stage 2 ---
                with ui.expansion(group="group") as stage2_expander:
                    stage2_expander.classes('w-full')
                    with stage2_expander.add_slot('header'):
                        ui.icon(name = 'auto_awesome',size='md').classes('mr-2')
                        ui.label('Stage 2: Generate Descriptions').classes('text-xl font-semibold text-black-800')
                    # The on_back callback closes the current expander and opens the previous one
                    StageTwo(
                        on_complete=lambda: stage3_expander.open(),
                        on_back=lambda: (stage2_expander.close(), stage1_expander.open())
                    )
            with ui.column().classes('w-1/4'):
                # --- Expander for Stage 3 ---
                with ui.expansion(group="group") as stage3_expander:
                    stage3_expander.classes('w-full')
                    with stage3_expander.add_slot('header'):
                        ui.icon(name = 'hub',size='md').classes('mr-2')
                        # Place a label inside the slot and apply your desired text styles
                        ui.label('Stage 3: Embedding').classes('text-xl font-semibold text-black-800')
                    StageThree(
                        on_complete=lambda: stage4_expander.open(),
                        on_back=lambda: (stage3_expander.close(), stage2_expander.open())
                    )

            with ui.column().classes('w-1/4'):
                # --- Expander for Stage 4 ---
                with ui.expansion(group="group") as stage4_expander:
                    stage4_expander.classes('w-full')
                    with stage4_expander.add_slot('header'):
                        ui.icon(name = 'model_training',size='md').classes('mr-2')
                        # Place a label inside the slot and apply your desired text styles
                        ui.label('Stage 4: SQL Generation Setup').classes('text-xl font-semibold text-black-800')
                    
                    
                    def finalize_workflow():
                        """Marks the workflow as complete, closes the expander, and enables the chat."""
                        """Marks the workflow as complete, closes the expander, and enables the chat."""
                        app.storage.client['workflow_complete'] = True
                        stage4_expander.close()  # Collapse the stage 4 expander
                        stage4_expander.close()  # Collapse the stage 4 expander
                        ui.notify('Setup Complete! You can now chat with the database.', color='positive')

                    stage_four = StageFour(
                    stage_four = StageFour(
                        on_complete=finalize_workflow,
                        on_back=lambda: (stage4_expander.close(), stage3_expander.open())
                    )
                    await stage_four.load_and_build()

# --- Row for the Chat Interface, placed below the main workflow row ---
    with ui.row().classes('w-full justify-center pt-8'):
        with ui.column().classes('w-3/4 items-center gap-4'):
        with ui.column().classes('w-3/4 items-center gap-4'):
            ui.label('Project Zebu Chat').classes('text-4xl font-bold text-gray-600')

            # This container shows the placeholder when the workflow is not complete.
            with ui.column().classes('w-full').bind_visibility_from(app.storage.client, 'workflow_complete', value=False):
                ui.input(placeholder='Complete the setup above to enable chat...') \
                    .classes('w-full').props('outlined readonly size=xl')

            # This container shows the placeholder when the workflow is not complete.
            with ui.column().classes('w-full').bind_visibility_from(app.storage.client, 'workflow_complete', value=False):
                ui.input(placeholder='Complete the setup above to enable chat...') \
                    .classes('w-full').props('outlined readonly size=xl')

            # This container shows the actual ChatInterface when the workflow is complete.
            with ui.column().classes('w-full').bind_visibility_from(app.storage.client, 'workflow_complete'):
                ChatInterface()
            # This container shows the actual ChatInterface when the workflow is complete.
            with ui.column().classes('w-full').bind_visibility_from(app.storage.client, 'workflow_complete'):
                ChatInterface()

ui.run()
