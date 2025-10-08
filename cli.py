#!/usr/bin/env python3
"""
Octo Sales System CLI - Interactive Testing Interface

This CLI provides a comprehensive testing environment for the multi-agent sales workflow,
featuring detailed logging, structured output display, and conversation simulation.
"""

import sys
import os
import asyncio
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List
import argparse
import logging
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.json import JSON
from rich.layout import Layout
from rich.live import Live
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt, Confirm
from rich.syntax import Syntax
from rich.text import Text
from rich.tree import Tree

# Configure project path
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Import workflow components
from langgraph.graph import StateGraph, START, END
from app.agents.spin_workflow import extract_entities, map_entities_to_nodes, strategic_planning, write_response
from app.models.graph_schemas import ConvState, create_initial_state
from app.tools.graph_traversal import Neo4jGraphExplorer

# Initialize Rich console for beautiful output
console = Console()

class WorkflowLogger:
    """Advanced logging system for the multi-agent workflow"""
    
    def __init__(self):
        self.execution_log = []
        self.current_step = 0
        self.start_time = None
        self.node_timings = {}
        
    def start_workflow(self, initial_state: ConvState):
        """Initialize workflow logging"""
        self.start_time = datetime.now()
        self.execution_log = []
        self.current_step = 0
        
        console.print(Panel(
            f"🚀 Starting Octo Workflow\n"
            f"User ID: {initial_state['user_id']}\n"
            f"Thread ID: {initial_state['thread_id']}\n"
            f"Start Time: {self.start_time.strftime('%H:%M:%S')}",
            title="Workflow Initialization",
            border_style="green"
        ))
    
    def log_node_start(self, node_name: str, state: ConvState):
        """Log the start of a node execution"""
        self.current_step += 1
        start_time = datetime.now()
        self.node_timings[node_name] = {"start": start_time}
        
        console.print(f"\n🔄 Step {self.current_step}: Executing [bold cyan]{node_name}[/bold cyan]")
        
        # Show relevant state information
        if node_name == "extract_entities":
            self._show_message_input(state)
        elif node_name == "map_entities_to_nodes":
            self._show_extracted_entities(state)
        elif node_name == "strategic_planning":
            self._show_knowledge_context(state)
        elif node_name == "write_response":
            self._show_strategic_plan(state)
    
    def log_node_complete(self, node_name: str, result: Any, state: ConvState):
        """Log the completion of a node execution"""
        end_time = datetime.now()
        duration = end_time - self.node_timings[node_name]["start"]
        self.node_timings[node_name]["end"] = end_time
        self.node_timings[node_name]["duration"] = duration
        
        console.print(f"✅ [green]{node_name}[/green] completed in {duration.total_seconds():.2f}s")
        
        # Log the result
        self.execution_log.append({
            "step": self.current_step,
            "node": node_name,
            "duration": duration.total_seconds(),
            "result": self._serialize_result(result),
            "timestamp": end_time.isoformat()
        })
        
        # Display structured output
        self._display_node_output(node_name, result, state)
    
    def log_tool_usage(self, tool_name: str, args: Dict[str, Any], result: Any):
        """Log tool usage during workflow execution"""
        console.print(f"🔧 Tool: [yellow]{tool_name}[/yellow]")
        if args:
            console.print("   Args:", style="dim")
            for key, value in args.items():
                console.print(f"     {key}: {value}", style="dim")
    
    def _serialize_result(self, result: Any) -> Any:
        """Serialize complex objects for logging"""
        if hasattr(result, 'dict'):
            return result.dict()
        elif hasattr(result, '__dict__'):
            return result.__dict__
        return str(result)
    
    def _show_message_input(self, state: ConvState):
        """Display the input message for entity extraction"""
        messages = state.get('messages', [])
        if messages:
            last_message = messages[-1] if messages else "No messages"
            console.print(Panel(
                str(last_message),
                title="📨 Input Message",
                border_style="blue"
            ))
    
    def _show_extracted_entities(self, state: ConvState):
        """Display extracted entities"""
        entities = state.get('extracted_entities')
        if entities:
            table = Table(title="🏷️  Extracted Entities")
            table.add_column("Field", style="cyan")
            table.add_column("Value", style="white")
            
            for field, value in entities.__dict__.items():
                if not field.startswith('_'):
                    display_value = str(value) if value else "[dim]None[/dim]"
                    table.add_row(field, display_value)
            
            console.print(table)
    
    def _show_knowledge_context(self, state: ConvState):
        """Display knowledge context from graph retrieval"""
        context = state.get('knowledge_context')
        if context and hasattr(context, 'retrieved_nodes'):
            table = Table(title="🧠 Knowledge Graph Context")
            table.add_column("Node ID", style="cyan")
            table.add_column("Labels", style="green")
            table.add_column("Relevance", style="yellow")
            
            for node in context.retrieved_nodes or []:
                labels = ", ".join(node.labels) if hasattr(node, 'labels') else "Unknown"
                relevance = f"{node.relevance_score:.2f}" if hasattr(node, 'relevance_score') else "N/A"
                table.add_row(node.id, labels, relevance)
            
            console.print(table)
    
    def _show_strategic_plan(self, state: ConvState):
        """Display strategic plan from tactical agent"""
        plan = state.get('strategic_plan')
        if plan:
            console.print(Panel(
                f"Stage: [bold]{plan.current_spin_stage}[/bold]\n"
                f"Focus: {plan.next_question_focus}\n"
                f"Insights: {', '.join(plan.spin_insights) if plan.spin_insights else 'None'}",
                title="🎯 Strategic Plan",
                border_style="yellow"
            ))
    
    def _display_node_output(self, node_name: str, result: Any, state: ConvState):
        """Display formatted output for each node"""
        if node_name == "extract_entities":
            self._show_extracted_entities(state)
        elif node_name == "map_entities_to_nodes":
            self._show_knowledge_context(state)
        elif node_name == "strategic_planning":
            self._show_strategic_plan(state)
        elif node_name == "write_response":
            response = state.get('response_metadata', result)
            if isinstance(result, str):
                console.print(Panel(
                    result,
                    title="💬 Generated Response",
                    border_style="magenta"
                ))
    
    def show_execution_summary(self):
        """Display complete execution summary"""
        total_time = datetime.now() - self.start_time if self.start_time else 0
        
        # Execution Summary Table
        table = Table(title="📊 Execution Summary")
        table.add_column("Step", style="cyan")
        table.add_column("Node", style="green")
        table.add_column("Duration (s)", style="yellow", justify="right")
        table.add_column("Status", style="white")
        
        for log_entry in self.execution_log:
            table.add_row(
                str(log_entry["step"]),
                log_entry["node"],
                f"{log_entry['duration']:.2f}",
                "✅ Success"
            )
        
        console.print(table)
        console.print(f"\n🏁 Total Execution Time: [bold]{total_time.total_seconds():.2f}s[/bold]")


class OctoWorkflowCLI:
    """Main CLI class for testing the Octo workflow"""
    
    def __init__(self):
        self.logger = WorkflowLogger()
        self.graph = self._build_graph()
        self.conversation_history = []
        
    def _build_graph(self) -> StateGraph:
        """Build and compile the LangGraph workflow"""
        graph = StateGraph(ConvState)
        
        # Add nodes
        graph.add_node('extract_entities', self._wrapped_extract_entities)
        graph.add_node('map_entities_to_nodes', self._wrapped_map_entities)
        graph.add_node('strategic_planning', self._wrapped_strategic_planning)
        graph.add_node('write_response', self._wrapped_write_response)
        
        # Add edges
        graph.add_edge(START, 'extract_entities')
        graph.add_edge('extract_entities', 'map_entities_to_nodes')
        graph.add_edge('map_entities_to_nodes', 'strategic_planning')
        graph.add_edge('strategic_planning', 'write_response')
        graph.add_edge('write_response', END)
        
        return graph.compile()
    
    # Wrapped node functions for logging
    async def _wrapped_extract_entities(self, state: ConvState):
        self.logger.log_node_start("extract_entities", state)
        result = await extract_entities(state)
        self.logger.log_node_complete("extract_entities", result, state)
        return result
    
    async def _wrapped_map_entities(self, state: ConvState):
        self.logger.log_node_start("map_entities_to_nodes", state)
        result = await map_entities_to_nodes(state)
        self.logger.log_node_complete("map_entities_to_nodes", result, state)
        return result
    
    async def _wrapped_strategic_planning(self, state: ConvState):
        self.logger.log_node_start("strategic_planning", state)
        result = await strategic_planning(state)
        self.logger.log_node_complete("strategic_planning", result, state)
        return result
    
    async def _wrapped_write_response(self, state: ConvState):
        self.logger.log_node_start("write_response", state)
        result = await write_response(state)
        self.logger.log_node_complete("write_response", result, state)
        return result
    
    async def run_single_message(self, message: str, user_id: str = None, thread_id: str = None):
        """Process a single message through the workflow"""
        user_id = user_id or f"test_user_{uuid.uuid4().hex[:8]}"
        thread_id = thread_id or f"thread_{uuid.uuid4().hex[:8]}"
        
        # Create initial state
        initial_state = create_initial_state(user_id, thread_id, message)
        
        # Start logging
        self.logger.start_workflow(initial_state)
        
        try:
            # Execute workflow
            final_state = await self.graph.ainvoke(initial_state)
            
            # Show summary
            self.logger.show_execution_summary()
            
            return final_state
            
        except Exception as e:
            console.print(f"❌ [red]Workflow failed:[/red] {str(e)}")
            raise
    
    async def interactive_conversation(self):
        """Start an interactive conversation session with persistent state"""
        console.print(Panel(
            "🤖 Octo Interactive Sales Conversation\n\n"
            "[yellow]Commands:[/yellow]\n"
            "  • [cyan]quit/exit[/cyan] - End the session\n"
            "  • [cyan]history[/cyan] - Show conversation history\n"
            "  • [cyan]reset[/cyan] - Start a new conversation\n"
            "  • [cyan]profile[/cyan] - Show current user profile\n"
            "  • [cyan]debug[/cyan] - Toggle debug mode\n\n"
            "[green]Start chatting as a potential dental student![/green]",
            title="🦷 Octo Sales Agent",
            border_style="blue"
        ))
        
        # Initialize persistent conversation state
        user_id = f"interactive_{uuid.uuid4().hex[:8]}"
        thread_id = f"session_{uuid.uuid4().hex[:8]}"
        conversation_state = None
        debug_mode = False
        turn_count = 0
        
        console.print(f"\n[dim]Session ID: {user_id} | Thread: {thread_id}[/dim]")
        console.print("[green]🤖 Octo:[/green] Olá! Sou o Octo, assistente especializado em cursos de Implantodontia Digital da MR Digital. Como posso ajudá-lo hoje?")
        
        while True:
            try:
                turn_count += 1
                
                # Get user input with conversation context
                message = Prompt.ask(f"\n[bold cyan]👤 Você[/bold cyan] [dim](turn {turn_count})[/dim]")
                
                # Handle special commands
                if message.lower() in ['quit', 'exit']:
                    console.print("\n[green]🤖 Octo:[/green] Foi um prazer conversar com você! Até mais! 👋")
                    break
                elif message.lower() == 'history':
                    self._show_conversation_history()
                    turn_count -= 1  # Don't count command as a turn
                    continue
                elif message.lower() == 'reset':
                    await self._reset_conversation()
                    user_id = f"interactive_{uuid.uuid4().hex[:8]}"
                    thread_id = f"session_{uuid.uuid4().hex[:8]}"
                    conversation_state = None
                    turn_count = 0
                    console.print(f"\n[dim]New Session ID: {user_id} | Thread: {thread_id}[/dim]")
                    console.print("[green]🤖 Octo:[/green] Olá! Vamos começar uma nova conversa. Como posso ajudá-lo?")
                    continue
                elif message.lower() == 'profile':
                    self._show_user_profile(conversation_state)
                    turn_count -= 1
                    continue
                elif message.lower() == 'debug':
                    debug_mode = not debug_mode
                    status = "enabled" if debug_mode else "disabled"
                    console.print(f"🔧 Debug mode {status}")
                    turn_count -= 1
                    continue
                
                # Process the conversation message
                self.conversation_history.append({
                    "role": "user", 
                    "content": message, 
                    "timestamp": datetime.now(),
                    "turn": turn_count
                })
                
                # Create or update conversation state
                if conversation_state is None:
                    # First message - create initial state
                    conversation_state = create_initial_state(user_id, thread_id, message)
                else:
                    # Continue existing conversation - add message to state
                    conversation_state = self._add_message_to_state(conversation_state, message)
                
                if debug_mode:
                    console.print(f"[dim]🔍 Processing message with {len(conversation_state.get('messages', []))} total messages[/dim]")
                
                # Execute workflow with conversation context
                start_time = datetime.now()
                final_state = await self._run_conversational_workflow(conversation_state, debug_mode)
                duration = (datetime.now() - start_time).total_seconds()
                
                # Update conversation state for next turn
                conversation_state = final_state
                
                # Extract and display the AI response
                ai_response = self._extract_ai_response(final_state)
                
                # Store AI response in history
                self.conversation_history.append({
                    "role": "assistant", 
                    "content": ai_response, 
                    "timestamp": datetime.now(),
                    "turn": turn_count,
                    "processing_time": duration
                })
                
                # Display AI response with nice formatting
                console.print(f"\n[green]🤖 Octo:[/green] {ai_response}")
                
                if debug_mode:
                    console.print(f"[dim]⏱️ Response generated in {duration:.2f}s[/dim]")
                    self._show_debug_info(final_state)
                
            except KeyboardInterrupt:
                console.print("\n\n👋 Conversation interrupted. Goodbye!")
                break
            except Exception as e:
                console.print(f"❌ [red]Error processing message:[/red] {str(e)}")
                if debug_mode:
                    import traceback
                    console.print(f"[dim]{traceback.format_exc()}[/dim]")
                console.print("💡 Try typing your message again or 'reset' to start over.")
    
    def _add_message_to_state(self, state: ConvState, message: str) -> ConvState:
        """Add a new message to existing conversation state"""
        # Add the new message to the messages list
        current_messages = state.get('messages', [])
        current_messages.append(message)
        
        # Update the state with new message and timestamp
        updated_state = state.copy()
        updated_state['messages'] = current_messages
        updated_state['last_activity'] = datetime.now()
        
        return updated_state
    
    async def _run_conversational_workflow(self, state: ConvState, debug_mode: bool = False):
        """Run the workflow with minimal logging for conversational flow"""
        if debug_mode:
            # Full logging for debug mode
            self.logger.start_workflow(state)
        
        try:
            final_state = await self.graph.ainvoke(state)
            
            if debug_mode:
                self.logger.show_execution_summary()
                
            return final_state
        except Exception as e:
            if debug_mode:
                console.print(f"❌ [red]Workflow failed:[/red] {str(e)}")
            raise
    
    def _extract_ai_response(self, state: ConvState) -> str:
        """Extract the AI response from the final workflow state"""
        # Try different ways to get the response
        if state['messages'][-1]:
            return state['messages'][-1]
        return state.get('response_metadata', "Desculpe, não consegui gerar uma resposta.")
    
    def _show_user_profile(self, state: ConvState):
        """Display current user profile based on conversation state"""
        if not state:
            console.print("📭 No conversation data yet. Start chatting to build your profile!")
            return
        
        entities = state.get('extracted_entities')
        persona = state.get('persona_assessment') 
        profile = state.get('conversation_profile')
        
        console.print(Panel(
            self._format_profile_info(entities, persona, profile),
            title="👤 Your Profile",
            border_style="cyan"
        ))
    
    def _format_profile_info(self, entities, persona, profile):
        """Format user profile information"""
        info = []
        
        if entities:
            if entities.especialidade:
                info.append(f"🏥 Especialidade: {entities.especialidade}")
            if entities.experiencia:
                info.append(f"📅 Experiência: {entities.experiencia}")
            if entities.dores_verbalizadas:
                info.append(f"😰 Dores: {', '.join(entities.dores_verbalizadas)}")
            if entities.desejos_expressos:
                info.append(f"🎯 Objetivos: {', '.join(entities.desejos_expressos)}")
            if entities.termos_tecnicos:
                info.append(f"🔬 Termos Técnicos: {', '.join(entities.termos_tecnicos)}")
        
        if persona:
            info.append(f"👤 Persona: {persona.matched_persona}")
            info.append(f"🎯 Confiança: {persona.persona_confidence:.0%}")
        
        if profile:
            info.append(f"� Estágio: {profile.lead_stage}")
            info.append(f"⭐ Qualificação: {profile.qualification_score:.0%}")
        
        return "\n".join(info) if info else "Nenhuma informação coletada ainda."
    
    def _show_debug_info(self, state: ConvState):
        """Show debug information about the conversation state"""
        console.print("\n[dim]--- Debug Info ---[/dim]")
        console.print(f"[dim]Messages: {len(state.get('messages', []))}")
        console.print(f"[dim]Current Agent: {state.get('current_agent', 'unknown')}")
        console.print(f"[dim]Processing Stage: {state.get('processing_stage', 'unknown')}")
        console.print(f"[dim]Errors: {state.get('error_count', 0)}[/dim]")
    
    async def _reset_conversation(self):
        """Reset the conversation state"""
        self.conversation_history = []
        console.print("🔄 [yellow]Conversation reset! Starting fresh...[/yellow]")
    
    def _show_conversation_history(self):
        """Display conversation history"""
        if not self.conversation_history:
            console.print("📭 No conversation history yet.")
            return
        
        table = Table(title="💬 Conversation History")
        table.add_column("Time", style="dim")
        table.add_column("Role", style="cyan")
        table.add_column("Message", style="white")
        
        for entry in self.conversation_history:
            time_str = entry["timestamp"].strftime("%H:%M:%S")
            role = "👤 You" if entry["role"] == "user" else "🤖 Octo"
            message = entry["content"][:100] + "..." if len(entry["content"]) > 100 else entry["content"]
            table.add_row(time_str, role, message)
        
        console.print(table)
    
    async def run_test_scenarios(self):
        """Run predefined test scenarios"""
        scenarios = [
            {
                "name": "Experienced Dentist with Lab Issues",
                "message": "Bom dia.. Meu interesse é sobre facilidade de trabalho, economia de tempo( e também de dinheiro) e atualização. Tenho dificuldade com laboratórios que trabalham bem.. Tenho 42 anos de formada e meu protetico esta se aposentando."
            },
            {
                "name": "Digital Beginner with Equipment",
                "message": "Quero fazer curso de implante fluxo digital. Bacana. Eu até hoje comprei um escanner e um computador pra rodar o programa acho que vai me.ajudar."
            },
            {
                "name": "Prótese Specialist",
                "message": "Eu já faço cirurgia guiada. Mas, gostaria de aprender o planejamento reverso que vc propõe e simplificar meus planejamentos. Faço parte do planejamento reverso com o laboratório de prótese, com enceramento diagnostico."
            },
            {
                "name": "Insecure Implantologist",
                "message": "Já sou implantodontista, mais ainda muito inseguro nas cirurgias. Com este curso, acredito que posso melhorar nesta questão."
            },
            {
                "name": "Generic Lead",
                "message": "Olá! Quero informações sobre a imersão em Implantodontia Digital."
            }
        ]
        
        console.print(Panel(
            "🧪 Running Test Scenarios",
            title="Test Mode",
            border_style="yellow"
        ))
        
        for i, scenario in enumerate(scenarios, 1):
            console.print(f"\n{'='*60}")
            console.print(f"📝 Scenario {i}: [bold]{scenario['name']}[/bold]")
            console.print(f"{'='*60}")
            
            try:
                await self.run_single_message(scenario['message'])
                
                if i < len(scenarios):
                    if not Confirm.ask("Continue to next scenario?"):
                        break
                        
            except Exception as e:
                console.print(f"❌ Scenario failed: {str(e)}")
                if not Confirm.ask("Continue despite error?"):
                    break


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(description="Octo Sales System CLI")
    parser.add_argument("--mode", choices=["interactive", "test", "single"], 
                       default="interactive", help="CLI mode")
    parser.add_argument("--message", type=str, help="Single message to process")
    parser.add_argument("--user-id", type=str, help="User ID for the conversation")
    parser.add_argument("--thread-id", type=str, help="Thread ID for the conversation")
    
    args = parser.parse_args()
    
    cli = OctoWorkflowCLI()
    
    try:
        if args.mode == "single" and args.message:
            asyncio.run(cli.run_single_message(args.message, args.user_id, args.thread_id))
        elif args.mode == "test":
            asyncio.run(cli.run_test_scenarios())
        else:
            asyncio.run(cli.interactive_conversation())
    except KeyboardInterrupt:
        console.print("\n👋 Goodbye!")


if __name__ == "__main__":
    main()