  ---
  Step 1: Start the API Server

  cd C:\Users\User\Desktop\project\youtube_ai_factory
  venv\Scripts\activate

  # Install FastAPI dependencies if not already installed
  pip install fastapi uvicorn

  # Start the API server
  uvicorn youtube_ai_factory.api.app:app --reload --port 8000

  You should see:
  INFO:     Uvicorn running on http://127.0.0.1:8000
  INFO:     Started reloader process

  ---
  Step 2: Open API Documentation

  Open your browser and go to:
  http://localhost:8000/docs

  This shows the Swagger UI with all available endpoints.

  ---
  Step 3: Seed Test Data

  Open a new PowerShell terminal (keep the API server running):

  cd C:\Users\User\Desktop\project\youtube_ai_factory
  venv\Scripts\activate

  Create and run a seed script:

  python -c "
  import sys
  sys.path.insert(0, '.')

  from datetime import datetime
  import random
  from src.database.connection import get_db_session
  from src.database.models import (
      CandidateContent, StructureScore, HookScore,
      PenaltyScore, GovernanceConfig
  )

  categories = ['cooking', 'fitness', 'tech']
  structures = [
      'hook -> content -> payoff -> CTA',
      'question -> reveal -> deep-dive',
      'problem -> solution -> proof',
  ]
  hooks = ['curiosity', 'shock', 'promise', 'question', 'authority']

  with get_db_session() as session:
      for category in categories:
          # Create governance config
          gov = GovernanceConfig(category=category)
          session.merge(gov)

          # Create structure scores
          for struct in structures:
              score = StructureScore(
                  category=category,
                  structure_template=struct,
                  score=random.uniform(40, 80),
                  confidence=random.uniform(0.3, 0.9),
                  sample_count=random.randint(5, 50),
              )
              session.merge(score)

          # Create hook scores
          for hook in hooks:
              score = HookScore(
                  category=category,
                  hook_type=hook,
                  score=random.uniform(40, 80),
                  confidence=random.uniform(0.3, 0.9),
                  sample_count=random.randint(5, 50),
              )
              session.merge(score)

          # Create penalty scores
          for hook in hooks[:2]:
              penalty = PenaltyScore(
                  category=category,
                  entity_type='hook',
                  entity_key=hook,
                  penalty_score=random.uniform(0.1, 0.4),
                  sample_count=random.randint(3, 15),
              )
              session.merge(penalty)

          # Create test content
          for i in range(5):
              content = CandidateContent(
                  category=category,
                  structure_template=random.choice(structures),
                  hook_type=random.choice(hooks),
                  topic=f'Test topic {i+1}',
                  title=f'Amazing {category.title()} Tips #{i+1}',
                  hook_text=f'You wont believe what happens next...',
                  script=f'This is the full script content for video {i+1}. It contains all the details about {category}.',
                  generation_score=random.uniform(50, 90),
                  status='pending_review',
              )
              session.add(content)

      session.commit()
      print('Test data seeded successfully!')
  "

  ---
  Step 4: Test Dashboard Endpoints (Phase 8.1)

  Using curl or your browser:

  # Get full dashboard for cooking category
  curl http://localhost:8000/api/v1/dashboard/cooking

  # Get KPI overview
  curl http://localhost:8000/api/v1/dashboard/cooking/kpi

  # Get health metrics
  curl http://localhost:8000/api/v1/dashboard/cooking/health

  # Get diversity metrics
  curl http://localhost:8000/api/v1/dashboard/cooking/diversity

  Or just open in browser:
  - http://localhost:8000/api/v1/dashboard/cooking
  - http://localhost:8000/api/v1/dashboard/cooking/health

  ---
  Step 5: Test Review Endpoints (Phase 8.2)

  # Get content queue
  curl http://localhost:8000/api/v1/review/queue?category=cooking

  # Get specific content details (replace 1 with actual ID)
  curl http://localhost:8000/api/v1/review/content/1

  # Approve content
  curl -X POST http://localhost:8000/api/v1/review/content/1/approve -H "Content-Type: application/json" -H "X-Reviewer-Id: tester" -d "{\"priority\": 5}"

  # Reject content
  curl -X POST http://localhost:8000/api/v1/review/content/2/reject -H "Content-Type: application/json" -H "X-Reviewer-Id: tester" -d "{\"reason\": \"poor_hook\", \"notes\": \"Hook not engaging\"}"

  # Edit content
  curl -X POST http://localhost:8000/api/v1/review/content/3/edit -H "Content-Type: application/json" -H "X-Reviewer-Id: tester" -d "{\"title\": \"New Better Title\"}"

  # Get review analytics
  curl http://localhost:8000/api/v1/review/analytics/cooking

  ---
  Step 6: Test Governance Endpoints (Phase 8.3)

  # Get governance status
  curl http://localhost:8000/api/v1/governance/cooking

  # Get guardrail limits
  curl http://localhost:8000/api/v1/governance/guardrail-limits

  # Get safety rules
  curl http://localhost:8000/api/v1/governance/safety-rules

  # Check safety status
  curl http://localhost:8000/api/v1/governance/cooking/safety

  # Update governance config
  curl -X PATCH http://localhost:8000/api/v1/governance/cooking -H "Content-Type: application/json" -H "X-Operator-Id: admin" -d "{\"max_candidates_per_day\": 100, \"exploration_rate\": 0.15}"

  # Enable autonomous mode (shadow)
  curl -X POST http://localhost:8000/api/v1/governance/cooking/autonomous -H "Content-Type: application/json" -H "X-Operator-Id: admin" -d "{\"enabled\": true, \"shadow_mode\": true}"

  # Freeze a pattern
  curl -X POST http://localhost:8000/api/v1/governance/cooking/freeze -H "Content-Type: application/json" -H "X-Operator-Id: admin" -d "{\"entity_type\": \"hook\", \"entity_key\": \"shock\", \"reason\": \"Overused\"}"

  # Get frozen patterns
  curl http://localhost:8000/api/v1/governance/cooking/frozen-patterns

  ---
  Step 7: Test Using Swagger UI (Easier!)

  Go to http://localhost:8000/docs and:

  1. Click on any endpoint
  2. Click "Try it out"
  3. Fill in parameters
  4. Click "Execute"
  5. See the response

  ---
  Step 8: Test Core Modules (Python)

  python -c "
  import sys
  sys.path.insert(0, '.')

  # Test Phase 7: Autonomous Selector
  from youtube_ai_factory.core.selector import (
      AutonomousSelector,
      SelectionCandidate,
  )

  candidates = [
      SelectionCandidate(
          entity_type='structure',
          entity_key='hook -> content -> payoff -> CTA',
          category='cooking',
          viral_score=0.75,
          performance_score=0.80,
          performance_confidence=0.7,
          penalty_score=0.1,
          penalty_confidence=0.5,
          performance_samples=20,
          penalty_samples=5,
      ),
      SelectionCandidate(
          entity_type='structure',
          entity_key='question -> reveal -> deep-dive',
          category='cooking',
          viral_score=0.65,
          performance_score=0.60,
          performance_confidence=0.6,
          penalty_score=0.3,
          penalty_confidence=0.7,
          performance_samples=15,
          penalty_samples=8,
      ),
  ]

  selector = AutonomousSelector()
  result = selector.select(candidates, 'cooking', 'structure')

  print('=== Phase 7 Autonomous Selector Test ===')
  print(f'Selected: {result.selected.entity_key}')
  print(f'Final Weight: {result.selected.final_weight:.4f}')
  print(f'Mode: {result.execution_mode}')
  print(f'Guardrails: {result.guardrails_applied}')
  print()
  for exp in result.explanations:
      print(f'{exp.entity_key}:')
      print(f'  Viral: {exp.viral_score:.3f}, Perf: {exp.performance_score:.3f}, Penalty: {exp.penalty_score:.3f}')
      print(f'  Final Weight: {exp.final_weight:.4f}')
  "

  ---
  Quick Test Summary
  ┌──────────────┬─────────────────────────────────────────────────┐
  │     Test     │                   URL/Command                   │
  ├──────────────┼─────────────────────────────────────────────────┤
  │ API Health   │ http://localhost:8000/health                    │
  ├──────────────┼─────────────────────────────────────────────────┤
  │ Swagger Docs │ http://localhost:8000/docs                      │
  ├──────────────┼─────────────────────────────────────────────────┤
  │ Dashboard    │ http://localhost:8000/api/v1/dashboard/cooking  │
  ├──────────────┼─────────────────────────────────────────────────┤
  │ Review Queue │ http://localhost:8000/api/v1/review/queue       │
  ├──────────────┼─────────────────────────────────────────────────┤
  │ Governance   │ http://localhost:8000/api/v1/governance/cooking │
  └──────────────┴─────────────────────────────────────────────────┘
  ---
  Troubleshooting

  If you get import errors:
  # Make sure you're in the project directory
  cd C:\Users\User\Desktop\project\youtube_ai_factory

  # Set PYTHONPATH
  $env:PYTHONPATH = "C:\Users\User\Desktop\project\youtube_ai_factory"

  If API doesn't start:
  # Check for port conflicts
  netstat -ano | findstr :8000

  # Use a different port
  uvicorn youtube_ai_factory.api.app:app --reload --port 8080




  
  Once the server is running, you can test the API endpoints:

  1. Health Check:
  curl http://localhost:8000/health

  2. Dashboard Endpoints (Phase 8.1):
  # KPI Overview
  curl http://localhost:8000/api/v1/dashboard/kpi

  # System Health
  curl http://localhost:8000/api/v1/dashboard/health

  # Diversity Metrics
  curl "http://localhost:8000/api/v1/dashboard/diversity?category=tech"

  3. Review Endpoints (Phase 8.2):
  # Get pending content queue
  curl http://localhost:8000/api/v1/review/queue

  # Get specific content details
  curl http://localhost:8000/api/v1/review/content/1

  4. Governance Endpoints (Phase 8.3):
  # Get current config
  curl http://localhost:8000/api/v1/governance/config

  # Get frozen patterns
  curl http://localhost:8000/api/v1/governance/frozen-patterns

  You can also open http://localhost:8000/docs in your browser to access the interactive Swagger UI documentation for all endpoints.