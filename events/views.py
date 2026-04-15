from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.utils import timezone
from .models import Event, EventParticipant, EventTask, EventTaskResponse
from .serializers import EventSerializer, EventParticipantSerializer, EventTaskSerializer
from django.views.decorators.csrf import csrf_exempt
from core.permissions import IsAdmin

# Note: rate_event is defined below in this module and is registered in urls.py


class EventListView(generics.ListCreateAPIView):
    """List all active events or create a new event (admin only)"""
    queryset = Event.objects.filter(is_active=True)
    serializer_class = EventSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdmin()]
        return [permissions.AllowAny()]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        event_type = self.request.query_params.get('type', None)
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        return queryset.order_by('-start_date')
    
    def create(self, request, *args, **kwargs):
        """Override create to add debugging and validation"""
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {'error': 'Validation failed', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except Exception as e:
            import traceback
            return Response(
                {'error': str(e), 'traceback': traceback.format_exc()},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def perform_create(self, serializer):
        event = serializer.save(created_by=self.request.user)
        # Ensure the event is saved and visible
        event.refresh_from_db()


class EventDetailView(generics.RetrieveAPIView):
    """Get event details"""
    queryset = Event.objects.filter(is_active=True)
    serializer_class = EventSerializer
    permission_classes = [permissions.AllowAny]


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def participate_event(request, event_id):
    """Participate in an event (formerly buy)"""
    try:
        event = Event.objects.get(id=event_id, is_active=True)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Check if user is banned
    if request.user.is_banned:
        return Response({'error': 'You are banned and cannot participate in events'}, status=status.HTTP_403_FORBIDDEN)
    
    # Allow users to buy/enroll before event starts (allow earlier registration)
    now = timezone.now()
    if now > event.end_date:
        return Response({'error': 'Event has ended'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Check if already participating
    participant, created = EventParticipant.objects.get_or_create(
        event=event,
        user=request.user
    )
    
    if not created:
        return Response({'error': 'Already participating'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Update user statistics
    request.user.profile.events_participated += 1
    request.user.profile.save()
    
    # include tasks only if event has started
    tasks_data = []
    if now >= event.start_date:
        tasks = EventTask.objects.filter(event=event).order_by('id')
        tasks_data = EventTaskSerializer(tasks, many=True).data

    return Response({
        'message': 'Successfully registered for event',
        'participant': EventParticipantSerializer(participant).data,
        'tasks': tasks_data,
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def submit_event(request, event_id):
    """Submit event entry"""
    try:
        event = Event.objects.get(id=event_id, is_active=True)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Check if user is participating
    try:
        participant = EventParticipant.objects.get(event=event, user=request.user)
    except EventParticipant.DoesNotExist:
        return Response(
            {'error': 'You must register for the event first'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    submission = request.data.get('submission', '')
    if not submission:
        return Response({'error': 'Submission is required'}, status=status.HTTP_400_BAD_REQUEST)
    
    participant.submission = submission
    participant.save()
    
    return Response({
        'message': 'Submission received',
        'participant': EventParticipantSerializer(participant).data
    })


class EventLeaderboardView(generics.ListAPIView):
    """Get event leaderboard"""
    serializer_class = EventParticipantSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        event_id = self.request.query_params.get('event_id')
        if not event_id:
            return EventParticipant.objects.none()
        
        return EventParticipant.objects.filter(
            event_id=event_id
        ).order_by('-points_earned', 'participated_at')


class UserEventParticipationsView(generics.ListAPIView):
    """Get user's event participations"""
    serializer_class = EventParticipantSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return EventParticipant.objects.filter(
            user=self.request.user
        ).select_related('event').order_by('-participated_at')


class EventTaskCreateView(generics.CreateAPIView):
    """Admin can create tasks for an event"""
    permission_classes = [IsAdmin]
    serializer_class = EventTaskSerializer

    def perform_create(self, serializer):
        event_id = self.kwargs.get('event_id')
        event = Event.objects.get(id=event_id)
        serializer.save(event=event)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def submit_task_answer(request, event_id, task_id):
    """Participant submits an answer for an event task"""
    # Check if user is banned
    if request.user.is_banned:
        return Response({'error': 'You are banned and cannot submit answers'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        task = EventTask.objects.get(id=task_id, event_id=event_id)
    except EventTask.DoesNotExist:
        return Response({'error': 'Task not found'}, status=status.HTTP_404_NOT_FOUND)

    # ensure participant is registered
    try:
        participant = EventParticipant.objects.get(event=task.event, user=request.user)
    except EventParticipant.DoesNotExist:
        return Response({'error': 'You must register for the event first'}, status=status.HTTP_400_BAD_REQUEST)

    serializer = None
    from .serializers_extra import EventTaskSubmitSerializer
    serializer = EventTaskSubmitSerializer(data=request.data, context={'task': task, 'participant': participant})
    serializer.is_valid(raise_exception=True)

    answer = serializer.validated_data['answer']

    # normalize and check correctness
    def normalize_text(s):
        return ''.join(s.split()).lower()

    # Check previous attempts for this participant on this task
    prev = EventTaskResponse.objects.filter(task=task, participant=participant).order_by('submitted_at')
    if prev.filter(is_correct=True).exists():
        return Response({'error': 'Task already solved'}, status=status.HTTP_400_BAD_REQUEST)
    if prev.filter(is_correct=False).exists():
        return Response({'error': 'You have already attempted this task and cannot retry'}, status=status.HTTP_400_BAD_REQUEST)

    is_correct = False
    if task.answer_type in ('text', 'choice'):
        is_correct = normalize_text(answer) == normalize_text((task.correct_answer or ''))
    elif task.answer_type == 'code':
        # simple normalization for code: remove whitespace
        is_correct = normalize_text(answer) == normalize_text((task.correct_answer or ''))

    # Determine the time and award points based on timing among correct answers
    response = EventTaskResponse.objects.create(
        task=task,
        participant=participant,
        answer=answer,
        is_correct=is_correct,
        submitted_at=timezone.now()
    )

    # compute place among correct answers for this task
    if is_correct:
        correct_responses = list(EventTaskResponse.objects.filter(task=task, is_correct=True).order_by('submitted_at'))
        # rank is index in list (1-based)
        rank = correct_responses.index(response) + 1
        # award points: first gets full, second gets 80%, third 60%, fourth 40%, fifth 20%, else 10%
        multipliers = {1:1.0, 2:0.8, 3:0.6, 4:0.4, 5:0.2}
        multiplier = multipliers.get(rank, 0.1)
        points_awarded = int(round(task.max_points * multiplier))
        response.points_awarded = points_awarded
        response.save()
        # accumulate participant points_earned for tasks (not final event bonus)
        participant.points_earned += points_awarded
        participant.save()
    else:
        response.points_awarded = 0
        response.save()

    return Response({'message': 'Submission recorded', 'is_correct': is_correct, 'points_awarded': response.points_awarded})


@api_view(['POST'])
@permission_classes([IsAdmin])
def finalize_event(request, event_id):
    """Finalize event after end_date: compute rankings, award points, send notifications"""
    try:
        event = Event.objects.get(id=event_id)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)

    now = timezone.now()
    if now < event.end_date:
        return Response({'error': 'Event has not ended yet'}, status=status.HTTP_400_BAD_REQUEST)

    participants = list(EventParticipant.objects.filter(event=event).select_related('user'))
    if not participants:
        return Response({'message': 'No participants to finalize'})

    # compute per-participant totals
    participant_scores = {}
    max_possible = 0
    for task in event.tasks.all():
        max_possible += task.max_points
        # for each task, responses already awarded points accordingly

    for p in participants:
        total = p.points_earned  # accumulated from task responses
        participant_scores[p.id] = {'participant': p, 'score': total}

    # sort by score desc, tie-breaker earliest average response time
    def avg_submission_time(participant):
        res = EventTaskResponse.objects.filter(participant=participant, is_correct=True)
        if not res.exists():
            return None
        ts = [r.submitted_at.timestamp() for r in res]
        return sum(ts)/len(ts)

    sorted_participants = sorted(participant_scores.values(), key=lambda x: (x['score'], - (avg_submission_time(x['participant']) or 0)), reverse=True)

    # award place bonuses and mark winners (top 5 get messages)
    place_bonus = {1:1.0, 2:0.6, 3:0.4, 4:0.2, 5:0.1}

    awarded = []
    for idx, item in enumerate(sorted_participants, start=1):
        p = item['participant']
        base_score = item['score']
        # place bonus
        bonus_multiplier = place_bonus.get(idx, 0)
        bonus_points = int(round(event.points_reward * bonus_multiplier))
        if bonus_points > 0:
            p.points_earned += bonus_points
            p.save()
            u = p.user
            u.points += bonus_points
            u.save()
        # mark winners (is_winner True for top N? We'll set True for top 1)
        if idx == 1:
            p.is_winner = True
            p.save()
        # notify users
        # compute rate out of 100
        rate = 0
        if max_possible > 0:
            rate = int(round((base_score / max_possible) * 100))
        # send notification via realtime server API
        try:
            import requests, os
            REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
            if idx == 1:
                msg = f"CONGRATULATIONS! In {event.title} you got 1st place and earned {base_score + (bonus_points if bonus_points else 0)} points"
            elif idx <=5:
                msg = f"CONGRATULATIONS! In {event.title} you got {idx} place and earned {base_score + (bonus_points if bonus_points else 0)} points"
            else:
                msg = f"You got {rate} out of 100 and placed {idx} in {event.title}"

            requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                'userId': p.user.id,
                'type': 'event_result',
                'message': msg,
                'data': {'event_id': event.id, 'place': idx, 'points': base_score}
            }, timeout=3)
        except Exception:
            pass

        awarded.append({'user_id': p.user.id, 'username': p.user.username, 'place': idx, 'score': base_score})

    return Response({'message': 'Event finalized', 'results': awarded})


@api_view(['POST'])
@permission_classes([IsAdmin])
def rate_event(request, event_id):
    """Admin rates event participants after event end"""
    try:
        event = Event.objects.get(id=event_id)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)

    now = timezone.now()
    if now < event.end_date:
        return Response({'error': 'Event has not ended yet'}, status=status.HTTP_400_BAD_REQUEST)

    ratings = request.data.get('ratings')  # expected: [{'participant_id': id, 'score': 10}, ...]
    if not isinstance(ratings, list):
        return Response({'error': 'Ratings must be a list of objects'}, status=status.HTTP_400_BAD_REQUEST)

    # Apply ratings
    for r in ratings:
        pid = r.get('participant_id')
        score = r.get('score')
        try:
            participant = EventParticipant.objects.get(id=pid, event=event)
            participant.score = int(score)
            participant.save()
        except EventParticipant.DoesNotExist:
            continue

    # Determine winner(s)
    participants = list(EventParticipant.objects.filter(event=event).order_by('-score', 'participated_at'))
    if not participants:
        return Response({'message': 'No participants to rate'})

    top_score = participants[0].score
    winners = [p for p in participants if p.score == top_score and top_score > 0]

    # Reset previous winners then set current winners
    EventParticipant.objects.filter(event=event, is_winner=True).update(is_winner=False)

    awarded = []
    for winner in winners:
        winner.is_winner = True
        # award event base points
        winner.points_earned = event.points_reward
        winner.save()
        u = winner.user
        u.points += event.points_reward
        u.save()
        # award badge if provided
        if event.badge:
            from achievements.models import UserAchievement
            try:
                UserAchievement.objects.get_or_create(user=u, achievement=event.badge)
            except Exception:
                # ignore duplicate achievement
                pass

        # send realtime notification to winner about rating/award
        try:
            import requests, os
            REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
            msg = f"You were chosen as a winner in {event.title} and earned {event.points_reward} points"
            requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                'userId': u.id,
                'type': 'event_award',
                'message': msg,
                'data': {'event_id': event.id, 'points': event.points_reward}
            }, timeout=3)
        except Exception:
            pass

        awarded.append({'user_id': u.id, 'username': u.username})

    return Response({'message': 'Ratings applied', 'winners': awarded})


@api_view(['POST'])
@permission_classes([IsAdmin])
def update_participant(request, event_id, participant_id):
    """Admin can update participant's score/points and assign badge"""
    try:
        event = Event.objects.get(id=event_id)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)

    try:
        participant = EventParticipant.objects.get(id=participant_id, event=event)
    except EventParticipant.DoesNotExist:
        return Response({'error': 'Participant not found'}, status=status.HTTP_404_NOT_FOUND)

    data = request.data
    changed = False
    score = data.get('score')
    points = data.get('points_earned')
    is_winner = data.get('is_winner')
    badge_id = data.get('awarded_badge')

    # preserve previous values to compute deltas and detect transitions
    prev_points = participant.points_earned
    prev_is_winner = participant.is_winner

    if score is not None:
        try:
            participant.score = int(score)
            changed = True
        except Exception:
            pass

    if points is not None:
        try:
            new_points = int(points)
            delta = new_points - participant.points_earned
            participant.points_earned = new_points
            changed = True
            # add delta to user's total points
            if delta != 0:
                participant.user.points += delta
                participant.user.save()
        except Exception:
            pass

    if is_winner is not None:
        participant.is_winner = bool(is_winner)
        changed = True
        # if winner toggled on, award event base reward to user (if any)
        if participant.is_winner and not prev_is_winner and event.points_reward:
            participant.points_earned += event.points_reward
            participant.user.points += event.points_reward
            participant.user.save()

    if badge_id:
        from achievements.models import Achievement, UserAchievement
        try:
            badge = Achievement.objects.get(id=badge_id)
            participant.awarded_badge = badge
            changed = True
            # grant achievement to user (signal will credit points and notify)
            UserAchievement.objects.get_or_create(user=participant.user, achievement=badge)
            # send badge notification
            try:
                import requests, os
                REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
                msg = f"You earned a badge: {badge.name} for {event.title}"
                requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                    'userId': participant.user.id,
                    'type': 'award',
                    'message': msg,
                    'data': {'event_id': event.id, 'badge_id': badge.id}
                }, timeout=3)
            except Exception:
                pass
        except Achievement.DoesNotExist:
            pass

    if changed:
        participant.save()

        # if points were changed (other than badge) send notification
        try:
            import requests, os
            REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
            if prev_points != participant.points_earned:
                pts_diff = participant.points_earned - prev_points
                msg = f"You received {pts_diff} points for {event.title}" if pts_diff > 0 else f"Your points for {event.title} have been updated."
                requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                    'userId': participant.user.id,
                    'type': 'points_update',
                    'message': msg,
                    'data': {'event_id': event.id, 'points': participant.points_earned}
                }, timeout=3)

            # notify if marked winner
            if participant.is_winner and not prev_is_winner:
                try:
                    msg = f"CONGRATULATIONS! You were marked as winner in {event.title} and earned {event.points_reward} points"
                    requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                        'userId': participant.user.id,
                        'type': 'event_award',
                        'message': msg,
                        'data': {'event_id': event.id, 'points': event.points_reward}
                    }, timeout=3)
                except Exception:
                    pass
        except Exception:
            pass

    return Response({'message': 'Participant updated', 'participant': EventParticipantSerializer(participant).data})