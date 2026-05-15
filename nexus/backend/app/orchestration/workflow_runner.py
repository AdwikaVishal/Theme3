"""
NEXUS — LangGraph Orchestration Engine
Full multi-node StateGraph with checkpointing, conditional routing,
confidence thresholds, and recovery loops.
"""
import asyncio
from typing import Any

from langgraph.graph import END, StateGraph
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import start_span
from app.orchestration.state_graph import NexusWorkflowState, WorkflowNode, Decision

logger = get_logger(__name__)
settings = get_settings()



# ─── Node: classify_event ─────────────────────────────────────────────────────

async def classify_event(state: NexusWorkflowState) -> NexusWorkflowState:
    """Classify incoming event by severity, type, and affected service."""
    from app.agents.orchestrator.classifier import EventClassifier

    with start_span("node.classify_event", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.CLASSIFY_EVENT
        state.add_log("Classifying incoming event...")

        classifier = EventClassifier()
        classification = await classifier.classify(state.raw_payload, state.source)
        state.classification = classification
        state.add_timeline_event("event_classified", {
            "severity": classification.severity,
            "type": classification.event_type,
            "service": classification.affected_service,
        })
        state.add_log(f"Event classified: {classification.event_type} [{classification.severity}]")
    return state


# ─── Node: build_task_graph ───────────────────────────────────────────────────

async def build_task_graph(state: NexusWorkflowState) -> NexusWorkflowState:
    """Determine which agents to dispatch based on classification."""
    from app.orchestration.planner import WorkflowPlanner

    with start_span("node.build_task_graph", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.BUILD_TASK_GRAPH
        state.add_log("Building agent task graph...")

        planner = WorkflowPlanner()
        agents = planner.plan(state.classification)
        state.planned_agents = agents
        state.add_log(f"Planned agents: {agents}")
    return state


# ─── Node: dispatch_agents ────────────────────────────────────────────────────

async def dispatch_agents(state: NexusWorkflowState) -> NexusWorkflowState:
    """Launch all planned agents concurrently."""
    from app.orchestration.dispatcher import AgentDispatcher

    with start_span("node.dispatch_agents", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.DISPATCH_AGENTS
        state.add_log(f"Dispatching {len(state.planned_agents)} agents in parallel...")

        dispatcher = AgentDispatcher()
        results = await dispatcher.dispatch_all(
            agents=state.planned_agents,
            workflow_state=state,
        )

        for result in results:
            state.record_agent_result(result)
            state.dispatched_agents.append(result.agent_name)

        state.add_log("All agents completed.")
    return state


# ─── Node: synthesis ──────────────────────────────────────────────────────────

async def synthesis(state: NexusWorkflowState) -> NexusWorkflowState:
    """Synthesize all agent results into a root cause analysis."""
    from app.agents.synthesis_agent.agent import SynthesisAgent

    with start_span("node.synthesis", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.SYNTHESIS
        state.add_log("Running synthesis over agent results...")

        agent = SynthesisAgent()
        result = await agent.run(state)
        state.rca_summary = result.data.get("rca_summary", "")
        state.confidence = result.data.get("confidence", 0.0)
        state.correlated_evidence = result.data.get("evidence", {})
        state.add_log(f"RCA generated. Confidence: {state.confidence:.2%}")
        state.add_timeline_event("synthesis_complete", {
            "confidence": state.confidence,
            "rca_length": len(state.rca_summary),
        })
    return state


# ─── Node: decision ───────────────────────────────────────────────────────────

async def decision(state: NexusWorkflowState) -> NexusWorkflowState:
    """Decide on action: rollback, escalate, notify, or monitor."""
    from app.agents.orchestrator.decision_engine import DecisionEngine

    with start_span("node.decision", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.DECISION
        state.add_log("Running decision engine...")

        engine = DecisionEngine()
        dec = await engine.decide(state)
        state.decision = dec

        requires_approval = state.confidence < settings.auto_action_confidence
        state.decision.requires_human_approval = requires_approval

        state.add_log(
            f"Decision: {dec.action} | Requires approval: {requires_approval}"
        )
        state.add_timeline_event("decision_made", {
            "action": dec.action,
            "confidence": dec.confidence,
            "requires_approval": requires_approval,
        })
    return state


# ─── Node: execute_action ─────────────────────────────────────────────────────

async def execute_action(state: NexusWorkflowState) -> NexusWorkflowState:
    """Execute the decided remediation action."""
    from app.agents.recovery_agent.agent import RecoveryAgent

    with start_span("node.execute_action", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.EXECUTE_ACTION
        action = state.decision.action if state.decision else "no_action"
        state.add_log(f"Executing action: {action}")

        if action == "rollback":
            agent = RecoveryAgent()
            result = await agent.execute_rollback(state)
            state.rollback_attempted = True
            state.rollback_succeeded = result.success
            state.actions_taken.append("rollback")
        elif action == "escalate":
            state.actions_taken.append("escalated_to_oncall")
        elif action == "no_action":
            state.actions_taken.append("monitored")

        state.add_timeline_event("action_executed", {"action": action})
    return state


# ─── Node: communications ─────────────────────────────────────────────────────

async def communications(state: NexusWorkflowState) -> NexusWorkflowState:
    """Post Slack updates, create Jira ticket, notify on-call."""
    from app.agents.communications_agent.agent import CommunicationsAgent

    with start_span("node.communications", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.COMMUNICATIONS
        state.add_log("Sending communications...")

        agent = CommunicationsAgent()
        result = await agent.run(state)
        state.slack_message_ts = result.data.get("slack_ts")
        state.jira_ticket_id = result.data.get("jira_id")
        state.add_log(f"Slack posted: {state.slack_message_ts} | Jira: {state.jira_ticket_id}")
    return state


# ─── Node: recovery ───────────────────────────────────────────────────────────

async def recovery(state: NexusWorkflowState) -> NexusWorkflowState:
    """Attempt workflow recovery on partial failure."""
    with start_span("node.recovery", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.RECOVERY
        state.recovery_attempted = True
        state.retry_count += 1
        state.add_log(f"Recovery attempt #{state.retry_count}")
        state.add_timeline_event("recovery_triggered", {"retry": state.retry_count})
        await asyncio.sleep(5 * state.retry_count)  # exponential-like backoff
        state.needs_recovery = False
        # Mark as failed here so the flag is persisted — routing functions
        # are pure in LangGraph and any mutations there are discarded.
        if state.retry_count >= state.max_retries:
            state.is_failed = True
    return state


# ─── Node: postmortem ─────────────────────────────────────────────────────────

async def postmortem(state: NexusWorkflowState) -> NexusWorkflowState:
    """Generate postmortem doc in Jira/Notion and store in episodic memory."""
    from app.agents.postmortem_agent.agent import PostmortemAgent

    with start_span("node.postmortem", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.POSTMORTEM
        state.add_log("Generating postmortem...")

        agent = PostmortemAgent()
        result = await agent.run(state)
        state.postmortem_generated = True
        state.postmortem_url = result.data.get("url")
        state.add_log(f"Postmortem created: {state.postmortem_url}")
    return state


# ─── Node: complete ───────────────────────────────────────────────────────────

async def complete(state: NexusWorkflowState) -> NexusWorkflowState:
    """Mark workflow as complete, save to episodic memory."""
    from app.memory.episodic_memory import store_incident

    with start_span("node.complete", {"workflow_id": state.workflow_id}):
        state.current_node = WorkflowNode.COMPLETE
        state.is_complete = True
        await store_incident(state)
        state.add_log("Workflow complete. Incident stored in memory.")
        state.add_timeline_event("workflow_complete", {
            "actions": state.actions_taken,
            "postmortem": state.postmortem_url,
        })
    return state


# ─── Routing Logic ────────────────────────────────────────────────────────────

def route_after_dispatch(state: NexusWorkflowState) -> str:
    if state.needs_recovery:
        return WorkflowNode.RECOVERY
    failed = [a for a, r in state.agent_results.items() if not r.success]
    if len(failed) == len(state.dispatched_agents):
        return WorkflowNode.RECOVERY
    return WorkflowNode.SYNTHESIS


def route_after_decision(state: NexusWorkflowState) -> str:
    if not state.decision:
        return WorkflowNode.RECOVERY
    if state.decision.requires_human_approval and not state.decision.approved:
        return WorkflowNode.COMMUNICATIONS  # notify & wait
    return WorkflowNode.EXECUTE_ACTION


def route_after_recovery(state: NexusWorkflowState) -> str:
    """Pure routing function — reads state only, never mutates it."""
    if state.retry_count >= state.max_retries:
        return WorkflowNode.COMMUNICATIONS
    return WorkflowNode.DISPATCH_AGENTS


def route_after_execute(state: NexusWorkflowState) -> str:
    return WorkflowNode.COMMUNICATIONS


def route_after_comms(state: NexusWorkflowState) -> str:
    sev = state.classification.severity if state.classification else "P4"
    if sev in ("P1", "P2"):
        return WorkflowNode.POSTMORTEM
    return WorkflowNode.COMPLETE


# ─── Graph Assembly ───────────────────────────────────────────────────────────

def build_workflow_graph(checkpointer=None) -> StateGraph:
    """Build and compile the full NEXUS LangGraph StateGraph."""

    builder = StateGraph(NexusWorkflowState)

    # Add nodes
    builder.add_node(WorkflowNode.CLASSIFY_EVENT, classify_event)
    builder.add_node(WorkflowNode.BUILD_TASK_GRAPH, build_task_graph)
    builder.add_node(WorkflowNode.DISPATCH_AGENTS, dispatch_agents)
    builder.add_node(WorkflowNode.SYNTHESIS, synthesis)
    builder.add_node(WorkflowNode.DECISION, decision)
    builder.add_node(WorkflowNode.EXECUTE_ACTION, execute_action)
    builder.add_node(WorkflowNode.COMMUNICATIONS, communications)
    builder.add_node(WorkflowNode.RECOVERY, recovery)
    builder.add_node(WorkflowNode.POSTMORTEM, postmortem)
    builder.add_node(WorkflowNode.COMPLETE, complete)

    # Linear edges
    builder.set_entry_point(WorkflowNode.CLASSIFY_EVENT)
    builder.add_edge(WorkflowNode.CLASSIFY_EVENT, WorkflowNode.BUILD_TASK_GRAPH)
    builder.add_edge(WorkflowNode.BUILD_TASK_GRAPH, WorkflowNode.DISPATCH_AGENTS)

    # Conditional routing
    builder.add_conditional_edges(
        WorkflowNode.DISPATCH_AGENTS,
        route_after_dispatch,
        {
            WorkflowNode.SYNTHESIS: WorkflowNode.SYNTHESIS,
            WorkflowNode.RECOVERY: WorkflowNode.RECOVERY,
        },
    )
    builder.add_edge(WorkflowNode.SYNTHESIS, WorkflowNode.DECISION)
    builder.add_conditional_edges(
        WorkflowNode.DECISION,
        route_after_decision,
        {
            WorkflowNode.EXECUTE_ACTION: WorkflowNode.EXECUTE_ACTION,
            WorkflowNode.COMMUNICATIONS: WorkflowNode.COMMUNICATIONS,
            WorkflowNode.RECOVERY: WorkflowNode.RECOVERY,
        },
    )
    builder.add_conditional_edges(
        WorkflowNode.RECOVERY,
        route_after_recovery,
        {
            WorkflowNode.DISPATCH_AGENTS: WorkflowNode.DISPATCH_AGENTS,
            WorkflowNode.COMMUNICATIONS: WorkflowNode.COMMUNICATIONS,
        },
    )
    builder.add_conditional_edges(
        WorkflowNode.EXECUTE_ACTION,
        route_after_execute,
        {WorkflowNode.COMMUNICATIONS: WorkflowNode.COMMUNICATIONS},
    )
    builder.add_conditional_edges(
        WorkflowNode.COMMUNICATIONS,
        route_after_comms,
        {
            WorkflowNode.POSTMORTEM: WorkflowNode.POSTMORTEM,
            WorkflowNode.COMPLETE: WorkflowNode.COMPLETE,
        },
    )
    builder.add_edge(WorkflowNode.POSTMORTEM, WorkflowNode.COMPLETE)
    builder.add_edge(WorkflowNode.COMPLETE, END)

    return builder.compile(checkpointer=checkpointer)
