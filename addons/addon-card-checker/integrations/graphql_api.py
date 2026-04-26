# -*- coding: utf-8 -*-
"""
GraphQL API for Card Checker
Complete GraphQL schema with queries, mutations, and subscriptions.
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List, Callable, AsyncGenerator
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import json

logger = logging.getLogger(__name__)

# Try to import graphql-core (optional dependency)
try:
    from graphql import (
        GraphQLSchema,
        GraphQLObjectType,
        GraphQLField,
        GraphQLString,
        GraphQLInt,
        GraphQLFloat,
        GraphQLBoolean,
        GraphQLList,
        GraphQLNonNull,
        GraphQLArgument,
        GraphQLInputObjectType,
        GraphQLInputField,
        GraphQLEnumType,
        GraphQLEnumValue,
        graphql,
        graphql_sync,
    )
    GRAPHQL_AVAILABLE = True
except ImportError:
    GRAPHQL_AVAILABLE = False
    logger.warning("graphql-core not installed. GraphQL API will use fallback implementation.")


class CardStatus(Enum):
    """Card status enum."""
    LIVE = "live"
    DEAD = "dead"
    UNKNOWN = "unknown"
    ERROR = "error"
    PENDING = "pending"


@dataclass
class Card:
    """Card data model."""
    id: str
    number: str
    exp_month: str
    exp_year: str
    cvv: str
    status: CardStatus = CardStatus.PENDING
    last_checked: Optional[datetime] = None
    site: Optional[str] = None
    response: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class CheckResult:
    """Check result data model."""
    id: str
    card_id: str
    status: CardStatus
    site: str
    response_code: Optional[str] = None
    message: Optional[str] = None
    time_ms: int = 0
    proxy: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class Site:
    """Site data model."""
    id: str
    name: str
    url: str
    enabled: bool = True
    success_rate: float = 0.0
    avg_response_time: float = 0.0
    total_checks: int = 0


@dataclass
class Stats:
    """Statistics data model."""
    total_cards: int = 0
    total_checks: int = 0
    live_cards: int = 0
    dead_cards: int = 0
    error_count: int = 0
    success_rate: float = 0.0
    avg_response_time: float = 0.0
    uptime_seconds: int = 0


class GraphQLAPI:
    """
    GraphQL API for Card Checker.
    
    Provides a complete GraphQL interface with:
    - Queries: cards, results, stats, sites
    - Mutations: addCard, runTest, updateConfig
    - Subscriptions: onTestComplete, onError
    """
    
    def __init__(self):
        """Initialize GraphQL API."""
        self.schema: Optional[Any] = None
        self._cards: Dict[str, Card] = {}
        self._results: List[CheckResult] = []
        self._sites: Dict[str, Site] = {}
        self._stats = Stats()
        self._config: Dict[str, Any] = {}
        
        # Subscription handlers
        self._subscribers: Dict[str, List[asyncio.Queue]] = {
            "onTestComplete": [],
            "onError": [],
        }
        
        # External handlers
        self._run_test_handler: Optional[Callable] = None
        self._data_provider: Optional[Callable] = None
        
        # Build schema
        if GRAPHQL_AVAILABLE:
            self.schema = self._build_schema()
    
    def set_handlers(
        self,
        run_test: Optional[Callable] = None,
        data_provider: Optional[Callable] = None
    ):
        """
        Set external handlers.
        
        Args:
            run_test: Handler for running card tests
            data_provider: Handler for getting current data
        """
        self._run_test_handler = run_test
        self._data_provider = data_provider
    
    def _build_schema(self) -> GraphQLSchema:
        """Build the GraphQL schema."""
        
        # Enums
        card_status_enum = GraphQLEnumType(
            "CardStatus",
            {
                "LIVE": GraphQLEnumValue("live"),
                "DEAD": GraphQLEnumValue("dead"),
                "UNKNOWN": GraphQLEnumValue("unknown"),
                "ERROR": GraphQLEnumValue("error"),
                "PENDING": GraphQLEnumValue("pending"),
            }
        )
        
        # Object Types
        card_type = GraphQLObjectType(
            "Card",
            lambda: {
                "id": GraphQLField(GraphQLNonNull(GraphQLString)),
                "number": GraphQLField(GraphQLString, resolve=lambda obj, info: self._mask_card(obj.number)),
                "expMonth": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.exp_month),
                "expYear": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.exp_year),
                "status": GraphQLField(card_status_enum, resolve=lambda obj, info: obj.status.value),
                "lastChecked": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.last_checked.isoformat() if obj.last_checked else None),
                "site": GraphQLField(GraphQLString),
                "response": GraphQLField(GraphQLString),
                "createdAt": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.created_at.isoformat()),
            }
        )
        
        result_type = GraphQLObjectType(
            "CheckResult",
            lambda: {
                "id": GraphQLField(GraphQLNonNull(GraphQLString)),
                "cardId": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.card_id),
                "status": GraphQLField(card_status_enum, resolve=lambda obj, info: obj.status.value),
                "site": GraphQLField(GraphQLString),
                "responseCode": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.response_code),
                "message": GraphQLField(GraphQLString),
                "timeMs": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.time_ms),
                "proxy": GraphQLField(GraphQLString),
                "timestamp": GraphQLField(GraphQLString, resolve=lambda obj, info: obj.timestamp.isoformat()),
            }
        )
        
        site_type = GraphQLObjectType(
            "Site",
            lambda: {
                "id": GraphQLField(GraphQLNonNull(GraphQLString)),
                "name": GraphQLField(GraphQLString),
                "url": GraphQLField(GraphQLString),
                "enabled": GraphQLField(GraphQLBoolean),
                "successRate": GraphQLField(GraphQLFloat, resolve=lambda obj, info: obj.success_rate),
                "avgResponseTime": GraphQLField(GraphQLFloat, resolve=lambda obj, info: obj.avg_response_time),
                "totalChecks": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.total_checks),
            }
        )
        
        stats_type = GraphQLObjectType(
            "Stats",
            lambda: {
                "totalCards": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.total_cards),
                "totalChecks": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.total_checks),
                "liveCards": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.live_cards),
                "deadCards": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.dead_cards),
                "errorCount": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.error_count),
                "successRate": GraphQLField(GraphQLFloat, resolve=lambda obj, info: obj.success_rate),
                "avgResponseTime": GraphQLField(GraphQLFloat, resolve=lambda obj, info: obj.avg_response_time),
                "uptimeSeconds": GraphQLField(GraphQLInt, resolve=lambda obj, info: obj.uptime_seconds),
            }
        )
        
        config_type = GraphQLObjectType(
            "Config",
            lambda: {
                "key": GraphQLField(GraphQLString),
                "value": GraphQLField(GraphQLString),
            }
        )
        
        # Input Types
        card_input = GraphQLInputObjectType(
            "CardInput",
            {
                "number": GraphQLInputField(GraphQLNonNull(GraphQLString)),
                "expMonth": GraphQLInputField(GraphQLNonNull(GraphQLString)),
                "expYear": GraphQLInputField(GraphQLNonNull(GraphQLString)),
                "cvv": GraphQLInputField(GraphQLNonNull(GraphQLString)),
            }
        )
        
        config_input = GraphQLInputObjectType(
            "ConfigInput",
            {
                "key": GraphQLInputField(GraphQLNonNull(GraphQLString)),
                "value": GraphQLInputField(GraphQLNonNull(GraphQLString)),
            }
        )
        
        # Query Type
        query_type = GraphQLObjectType(
            "Query",
            {
                "cards": GraphQLField(
                    GraphQLList(card_type),
                    args={
                        "status": GraphQLArgument(card_status_enum),
                        "limit": GraphQLArgument(GraphQLInt),
                        "offset": GraphQLArgument(GraphQLInt),
                    },
                    resolve=self._resolve_cards,
                ),
                "card": GraphQLField(
                    card_type,
                    args={"id": GraphQLArgument(GraphQLNonNull(GraphQLString))},
                    resolve=self._resolve_card,
                ),
                "results": GraphQLField(
                    GraphQLList(result_type),
                    args={
                        "cardId": GraphQLArgument(GraphQLString),
                        "status": GraphQLArgument(card_status_enum),
                        "site": GraphQLArgument(GraphQLString),
                        "limit": GraphQLArgument(GraphQLInt),
                    },
                    resolve=self._resolve_results,
                ),
                "stats": GraphQLField(
                    stats_type,
                    resolve=self._resolve_stats,
                ),
                "sites": GraphQLField(
                    GraphQLList(site_type),
                    args={"enabled": GraphQLArgument(GraphQLBoolean)},
                    resolve=self._resolve_sites,
                ),
                "site": GraphQLField(
                    site_type,
                    args={"id": GraphQLArgument(GraphQLNonNull(GraphQLString))},
                    resolve=self._resolve_site,
                ),
                "config": GraphQLField(
                    GraphQLList(config_type),
                    resolve=self._resolve_config,
                ),
            }
        )
        
        # Mutation Type
        mutation_type = GraphQLObjectType(
            "Mutation",
            {
                "addCard": GraphQLField(
                    card_type,
                    args={"input": GraphQLArgument(GraphQLNonNull(card_input))},
                    resolve=self._resolve_add_card,
                ),
                "addCards": GraphQLField(
                    GraphQLList(card_type),
                    args={"inputs": GraphQLArgument(GraphQLNonNull(GraphQLList(card_input)))},
                    resolve=self._resolve_add_cards,
                ),
                "removeCard": GraphQLField(
                    GraphQLBoolean,
                    args={"id": GraphQLArgument(GraphQLNonNull(GraphQLString))},
                    resolve=self._resolve_remove_card,
                ),
                "runTest": GraphQLField(
                    result_type,
                    args={
                        "cardId": GraphQLArgument(GraphQLNonNull(GraphQLString)),
                        "site": GraphQLArgument(GraphQLString),
                    },
                    resolve=self._resolve_run_test,
                ),
                "updateConfig": GraphQLField(
                    GraphQLBoolean,
                    args={"input": GraphQLArgument(GraphQLNonNull(config_input))},
                    resolve=self._resolve_update_config,
                ),
                "enableSite": GraphQLField(
                    site_type,
                    args={"id": GraphQLArgument(GraphQLNonNull(GraphQLString))},
                    resolve=self._resolve_enable_site,
                ),
                "disableSite": GraphQLField(
                    site_type,
                    args={"id": GraphQLArgument(GraphQLNonNull(GraphQLString))},
                    resolve=self._resolve_disable_site,
                ),
                "clearResults": GraphQLField(
                    GraphQLInt,
                    resolve=self._resolve_clear_results,
                ),
            }
        )
        
        # Subscription Type
        subscription_type = GraphQLObjectType(
            "Subscription",
            {
                "onTestComplete": GraphQLField(
                    result_type,
                    resolve=lambda obj, info: obj,
                ),
                "onError": GraphQLField(
                    GraphQLObjectType(
                        "Error",
                        {
                            "message": GraphQLField(GraphQLString),
                            "code": GraphQLField(GraphQLString),
                            "timestamp": GraphQLField(GraphQLString),
                        }
                    ),
                    resolve=lambda obj, info: obj,
                ),
            }
        )
        
        return GraphQLSchema(
            query=query_type,
            mutation=mutation_type,
            subscription=subscription_type,
        )
    
    # =========================================================================
    # Query Resolvers
    # =========================================================================
    
    def _resolve_cards(self, root, info, status=None, limit=None, offset=None):
        """Resolve cards query."""
        cards = list(self._cards.values())
        
        if status:
            cards = [c for c in cards if c.status.value == status]
        
        if offset:
            cards = cards[offset:]
        
        if limit:
            cards = cards[:limit]
        
        return cards
    
    def _resolve_card(self, root, info, id):
        """Resolve single card query."""
        return self._cards.get(id)
    
    def _resolve_results(self, root, info, cardId=None, status=None, site=None, limit=None):
        """Resolve results query."""
        results = self._results.copy()
        
        if cardId:
            results = [r for r in results if r.card_id == cardId]
        
        if status:
            results = [r for r in results if r.status.value == status]
        
        if site:
            results = [r for r in results if r.site == site]
        
        if limit:
            results = results[-limit:]
        
        return results
    
    def _resolve_stats(self, root, info):
        """Resolve stats query."""
        self._update_stats()
        return self._stats
    
    def _resolve_sites(self, root, info, enabled=None):
        """Resolve sites query."""
        sites = list(self._sites.values())
        
        if enabled is not None:
            sites = [s for s in sites if s.enabled == enabled]
        
        return sites
    
    def _resolve_site(self, root, info, id):
        """Resolve single site query."""
        return self._sites.get(id)
    
    def _resolve_config(self, root, info):
        """Resolve config query."""
        return [{"key": k, "value": str(v)} for k, v in self._config.items()]
    
    # =========================================================================
    # Mutation Resolvers
    # =========================================================================
    
    def _resolve_add_card(self, root, info, input):
        """Resolve addCard mutation."""
        import uuid
        card_id = str(uuid.uuid4())[:8]
        
        card = Card(
            id=card_id,
            number=input["number"],
            exp_month=input["expMonth"],
            exp_year=input["expYear"],
            cvv=input["cvv"],
        )
        
        self._cards[card_id] = card
        logger.info(f"Added card {card_id}")
        return card
    
    def _resolve_add_cards(self, root, info, inputs):
        """Resolve addCards mutation."""
        import uuid
        cards = []
        
        for input in inputs:
            card_id = str(uuid.uuid4())[:8]
            card = Card(
                id=card_id,
                number=input["number"],
                exp_month=input["expMonth"],
                exp_year=input["expYear"],
                cvv=input["cvv"],
            )
            self._cards[card_id] = card
            cards.append(card)
        
        logger.info(f"Added {len(cards)} cards")
        return cards
    
    def _resolve_remove_card(self, root, info, id):
        """Resolve removeCard mutation."""
        if id in self._cards:
            del self._cards[id]
            logger.info(f"Removed card {id}")
            return True
        return False
    
    def _resolve_run_test(self, root, info, cardId, site=None):
        """Resolve runTest mutation."""
        card = self._cards.get(cardId)
        if not card:
            return None
        
        # If handler is set, use it
        if self._run_test_handler:
            try:
                result_data = self._run_test_handler(card, site)
                result = CheckResult(
                    id=str(len(self._results) + 1),
                    card_id=cardId,
                    status=CardStatus(result_data.get("status", "unknown")),
                    site=result_data.get("site", site or "default"),
                    response_code=result_data.get("response_code"),
                    message=result_data.get("message"),
                    time_ms=result_data.get("time_ms", 0),
                    proxy=result_data.get("proxy"),
                )
            except Exception as e:
                logger.error(f"Test handler error: {e}")
                result = CheckResult(
                    id=str(len(self._results) + 1),
                    card_id=cardId,
                    status=CardStatus.ERROR,
                    site=site or "default",
                    message=str(e),
                )
        else:
            # Simulate a test result
            result = CheckResult(
                id=str(len(self._results) + 1),
                card_id=cardId,
                status=CardStatus.PENDING,
                site=site or "default",
                message="No test handler configured",
            )
        
        self._results.append(result)
        card.status = result.status
        card.last_checked = datetime.now()
        card.site = result.site
        card.response = result.response_code
        
        # Notify subscribers
        asyncio.create_task(self._notify_subscribers("onTestComplete", result))
        
        return result
    
    def _resolve_update_config(self, root, info, input):
        """Resolve updateConfig mutation."""
        key = input["key"]
        value = input["value"]
        self._config[key] = value
        logger.info(f"Updated config {key}={value}")
        return True
    
    def _resolve_enable_site(self, root, info, id):
        """Resolve enableSite mutation."""
        if id in self._sites:
            self._sites[id].enabled = True
            return self._sites[id]
        return None
    
    def _resolve_disable_site(self, root, info, id):
        """Resolve disableSite mutation."""
        if id in self._sites:
            self._sites[id].enabled = False
            return self._sites[id]
        return None
    
    def _resolve_clear_results(self, root, info):
        """Resolve clearResults mutation."""
        count = len(self._results)
        self._results.clear()
        return count
    
    # =========================================================================
    # Subscription Support
    # =========================================================================
    
    async def subscribe(self, subscription: str) -> AsyncGenerator:
        """
        Subscribe to an event.
        
        Args:
            subscription: Subscription name (onTestComplete, onError)
            
        Yields:
            Event data as it arrives
        """
        if subscription not in self._subscribers:
            raise ValueError(f"Unknown subscription: {subscription}")
        
        queue = asyncio.Queue()
        self._subscribers[subscription].append(queue)
        
        try:
            while True:
                data = await queue.get()
                yield data
        finally:
            self._subscribers[subscription].remove(queue)
    
    async def _notify_subscribers(self, subscription: str, data: Any):
        """Notify all subscribers of an event."""
        for queue in self._subscribers.get(subscription, []):
            await queue.put(data)
    
    async def publish_error(self, message: str, code: str = "UNKNOWN"):
        """Publish an error to subscribers."""
        error = {
            "message": message,
            "code": code,
            "timestamp": datetime.now().isoformat(),
        }
        await self._notify_subscribers("onError", error)
    
    # =========================================================================
    # Execution
    # =========================================================================
    
    async def execute(
        self,
        query: str,
        variables: Optional[Dict[str, Any]] = None,
        operation_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute a GraphQL query.
        
        Args:
            query: GraphQL query string
            variables: Query variables
            operation_name: Operation name for multi-operation documents
            
        Returns:
            GraphQL response with data and/or errors
        """
        if not GRAPHQL_AVAILABLE:
            return await self._fallback_execute(query, variables)
        
        if not self.schema:
            return {"errors": [{"message": "Schema not initialized"}]}
        
        try:
            result = await graphql(
                self.schema,
                query,
                variable_values=variables,
                operation_name=operation_name,
            )
            
            response = {}
            if result.data:
                response["data"] = result.data
            if result.errors:
                response["errors"] = [
                    {"message": str(e), "locations": e.locations, "path": e.path}
                    for e in result.errors
                ]
            
            return response
            
        except Exception as e:
            logger.error(f"GraphQL execution error: {e}")
            return {"errors": [{"message": str(e)}]}
    
    def execute_sync(
        self,
        query: str,
        variables: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Execute a GraphQL query synchronously."""
        if not GRAPHQL_AVAILABLE:
            return {"errors": [{"message": "graphql-core not installed"}]}
        
        if not self.schema:
            return {"errors": [{"message": "Schema not initialized"}]}
        
        try:
            result = graphql_sync(self.schema, query, variable_values=variables)
            
            response = {}
            if result.data:
                response["data"] = result.data
            if result.errors:
                response["errors"] = [{"message": str(e)} for e in result.errors]
            
            return response
            
        except Exception as e:
            return {"errors": [{"message": str(e)}]}
    
    async def _fallback_execute(
        self,
        query: str,
        variables: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Fallback execution when graphql-core is not available."""
        # Simple query parser for basic operations
        query = query.strip()
        
        if query.startswith("query") or query.startswith("{"):
            # Handle basic queries
            if "stats" in query:
                self._update_stats()
                return {"data": {"stats": {
                    "totalCards": self._stats.total_cards,
                    "totalChecks": self._stats.total_checks,
                    "liveCards": self._stats.live_cards,
                    "deadCards": self._stats.dead_cards,
                    "successRate": self._stats.success_rate,
                }}}
            elif "cards" in query:
                return {"data": {"cards": [
                    {"id": c.id, "number": self._mask_card(c.number), "status": c.status.value}
                    for c in self._cards.values()
                ]}}
            elif "sites" in query:
                return {"data": {"sites": [
                    {"id": s.id, "name": s.name, "enabled": s.enabled}
                    for s in self._sites.values()
                ]}}
        
        return {"errors": [{"message": "Fallback parser: query not supported. Install graphql-core for full support."}]}
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    def _mask_card(self, number: str) -> str:
        """Mask card number for display."""
        if len(number) >= 12:
            return f"{number[:6]}******{number[-4:]}"
        return number[:4] + "****" if len(number) >= 4 else "****"
    
    def _update_stats(self):
        """Update statistics from current data."""
        self._stats.total_cards = len(self._cards)
        self._stats.total_checks = len(self._results)
        self._stats.live_cards = sum(1 for c in self._cards.values() if c.status == CardStatus.LIVE)
        self._stats.dead_cards = sum(1 for c in self._cards.values() if c.status == CardStatus.DEAD)
        self._stats.error_count = sum(1 for r in self._results if r.status == CardStatus.ERROR)
        
        if self._stats.total_checks > 0:
            self._stats.success_rate = (self._stats.live_cards / self._stats.total_checks) * 100
            total_time = sum(r.time_ms for r in self._results)
            self._stats.avg_response_time = total_time / self._stats.total_checks
    
    # =========================================================================
    # Data Management
    # =========================================================================
    
    def add_site(self, id: str, name: str, url: str, enabled: bool = True) -> Site:
        """Add a site to the API."""
        site = Site(id=id, name=name, url=url, enabled=enabled)
        self._sites[id] = site
        return site
    
    def add_result(self, result: CheckResult):
        """Add a result and update card status."""
        self._results.append(result)
        
        if result.card_id in self._cards:
            card = self._cards[result.card_id]
            card.status = result.status
            card.last_checked = result.timestamp
            card.site = result.site
            card.response = result.response_code
        
        # Notify subscribers
        asyncio.create_task(self._notify_subscribers("onTestComplete", result))
    
    def get_schema_sdl(self) -> str:
        """Get the schema in SDL format."""
        return """
type Query {
    cards(status: CardStatus, limit: Int, offset: Int): [Card]
    card(id: String!): Card
    results(cardId: String, status: CardStatus, site: String, limit: Int): [CheckResult]
    stats: Stats
    sites(enabled: Boolean): [Site]
    site(id: String!): Site
    config: [Config]
}

type Mutation {
    addCard(input: CardInput!): Card
    addCards(inputs: [CardInput]!): [Card]
    removeCard(id: String!): Boolean
    runTest(cardId: String!, site: String): CheckResult
    updateConfig(input: ConfigInput!): Boolean
    enableSite(id: String!): Site
    disableSite(id: String!): Site
    clearResults: Int
}

type Subscription {
    onTestComplete: CheckResult
    onError: Error
}

enum CardStatus {
    LIVE
    DEAD
    UNKNOWN
    ERROR
    PENDING
}

type Card {
    id: String!
    number: String
    expMonth: String
    expYear: String
    status: CardStatus
    lastChecked: String
    site: String
    response: String
    createdAt: String
}

type CheckResult {
    id: String!
    cardId: String
    status: CardStatus
    site: String
    responseCode: String
    message: String
    timeMs: Int
    proxy: String
    timestamp: String
}

type Site {
    id: String!
    name: String
    url: String
    enabled: Boolean
    successRate: Float
    avgResponseTime: Float
    totalChecks: Int
}

type Stats {
    totalCards: Int
    totalChecks: Int
    liveCards: Int
    deadCards: Int
    errorCount: Int
    successRate: Float
    avgResponseTime: Float
    uptimeSeconds: Int
}

type Config {
    key: String
    value: String
}

type Error {
    message: String
    code: String
    timestamp: String
}

input CardInput {
    number: String!
    expMonth: String!
    expYear: String!
    cvv: String!
}

input ConfigInput {
    key: String!
    value: String!
}
"""


def create_schema() -> Optional[GraphQLSchema]:
    """
    Create and return the GraphQL schema.
    
    Returns:
        GraphQL schema or None if graphql-core is not available
    """
    api = GraphQLAPI()
    return api.schema
