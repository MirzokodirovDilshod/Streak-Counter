from datetime import date, timedelta
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db.models import Q, Count
from django.shortcuts import render, get_object_or_404, redirect
from .forms import ProfileForm, CounterForm, AvatarForm
from .models import Counter, Quote, Profile, FriendRequest, Completion, generate_friend_code

# ---------- Yordamchi: GitHub uslubidagi katakchalar ----------
def build_heatmap(user, weeks=48):
    today = date.today()
    this_monday = today - timedelta(days=today.weekday()) 
    start = this_monday - timedelta(weeks=weeks - 1)       
    rows = (Completion.objects
            .filter(counter__owner=user, day__gte=start, day__lte=today)
            .values('day')
            .annotate(n=Count('id')))
    counts = {r['day']: r['n'] for r in rows}
    total = Counter.objects.filter(owner=user).count()
    cells = []
    for i in range(weeks * 7):
        d = start + timedelta(days=i)
        if d > today:                                     
            cells.append({'day': d, 'level': 'future', 'count': 0})
            continue
        n = counts.get(d, 0)
        if n == 0:
            level = 0
        else:
            ratio = n / max(total, 1)                      
            if ratio >= 1:
                level = 4
            elif ratio >= 0.66:
                level = 3
            elif ratio >= 0.33:
                level = 2
            else:
                level = 1
        cells.append({'day': d, 'level': level, 'count': n})
    return cells, len(counts)                       

# ---------- Home ----------
@login_required
def home(request):
    counters = Counter.objects.filter(owner=request.user)
    total = counters.count()
    best = max([c.display_streak for c in counters], default=0)
    done_today = counters.filter(last_date=date.today()).count()
    cells, active_days = build_heatmap(request.user)
    quotes = Quote.objects.order_by('id')
    quote_total = quotes.count()
    if quote_total > 0:
        quote = quotes[date.today().toordinal() % quote_total]
    else:
        quote = None
    return render(request, 'streaks/home.html', {
        'counters': counters,
        'quote': quote,
        'total': total,
        'best': best,
        'done_today': done_today,
        'cells': cells,
        'active_days': active_days,})

# ---------- Counterlar ----------
@login_required
def done(request, counter_id):
    if request.method == 'POST':
        counter = get_object_or_404(Counter, id=counter_id, owner=request.user)
        counter.mark_done()
    return redirect('home')

@login_required
def add_counter(request):
    if request.method == 'POST':
        title = request.POST['title']
        Counter.objects.create(title=title, owner=request.user)
    return redirect('home')

@login_required
def remove_counter(request, counter_id):
    if request.method == 'POST':
        counter = get_object_or_404(Counter, id=counter_id, owner=request.user)
        counter.delete()
    return redirect('home')

@login_required
def edit_counter(request, counter_id):
    counter = get_object_or_404(Counter, id=counter_id, owner=request.user)
    if request.method == 'POST':
        form = CounterForm(request.POST, instance=counter)
        if form.is_valid():
            form.save()
            return redirect('home')
    else:
        form = CounterForm(instance=counter)
    return render(request, 'streaks/edit_counter.html', {'form': form})

# ---------- Ro'yxatdan o'tish ----------
def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.create(user=user, friend_code=generate_friend_code())
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'registration/signup.html', {'form': form})

# ---------- Friends ----------
@login_required
def friends(request):
    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'friend_code': generate_friend_code()},)
    incoming = FriendRequest.objects.filter(receiver=request.user, accepted=False)
    friendships = FriendRequest.objects.filter(
        Q(sender=request.user) | Q(receiver=request.user),
        accepted=True,)
    friend_users = []
    for f in friendships:
        if f.sender == request.user:
            friend_users.append(f.receiver)
        else:
            friend_users.append(f.sender)
    return render(request, 'streaks/friends.html', {
        'profile': profile,
        'incoming': incoming,
        'friendships': friendships,
        'friend_users': friend_users,
    })

@login_required
def send_request(request):
    if request.method == 'POST':
        code = request.POST['friend_code']
        profile = Profile.objects.filter(friend_code=code).first()
        if profile and profile.user != request.user:
            already = FriendRequest.objects.filter(
                Q(sender=request.user, receiver=profile.user) |
                Q(sender=profile.user, receiver=request.user)
            ).exists()
            if not already:
                FriendRequest.objects.create(sender=request.user, receiver=profile.user)
    return redirect('friends')

@login_required
def accept_request(request, request_id):
    if request.method == 'POST':
        friend_request = get_object_or_404(FriendRequest, id=request_id, receiver=request.user)
        friend_request.accepted = True
        friend_request.save()
    return redirect('friends')

@login_required
def decline_invite(request, request_id):
    if request.method == 'POST':
        invite = get_object_or_404(FriendRequest, id=request_id, receiver=request.user)
        invite.delete()
    return redirect('friends')
@login_required
def remove_friend(request, user_id):
    if request.method == 'POST':
        friend = get_object_or_404(User, id=user_id)
        FriendRequest.objects.filter(
            Q(sender=request.user, receiver=friend) | Q(sender=friend, receiver=request.user),
            accepted=True,
        ).delete()
    return redirect('friends')
@login_required
def friends_profile(request, user_id):
    friend = get_object_or_404(User, id=user_id)
    is_friend = FriendRequest.objects.filter(
        Q(sender=request.user, receiver=friend) | Q(sender=friend, receiver=request.user),
        accepted=True,
    ).exists()
    if not is_friend:
        return redirect('friends')
    counters = Counter.objects.filter(owner=friend)
    return render(request, 'streaks/friend_profile.html', {'friend': friend, 'counters': counters})
# ---------- Profile ----------
@login_required
def my_profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect('my_profile')
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'streaks/my_profile.html', {'form': form})
@login_required
def upload_avatar(request):
    if request.method == 'POST':
        profile, created = Profile.objects.get_or_create(
            user=request.user,
            defaults={'friend_code': generate_friend_code()},
        )
        form = AvatarForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
    return redirect('my_profile')