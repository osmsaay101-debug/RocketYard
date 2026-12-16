#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerState.h"

URYWorkCoopSubsystem* URYWorkCoopSubsystem::Get(const UObject* WorldContext)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World ? World->GetSubsystem<URYWorkCoopSubsystem>() : nullptr;
}

float URYWorkCoopSubsystem::CoopRadius(EWorkJobType Job)
{
	switch (Job)
	{
	case EWorkJobType::Woodcutting: return 700.f;	// the same tree (or the one next to it)
	case EWorkJobType::Mining:      return 1200.f;	// the same shaft / ore wall
	case EWorkJobType::Farming:     return 1500.f;	// the same corn rows
	case EWorkJobType::Fishing:
	default:                        return 2000.f;	// the same stretch of shore
	}
}

float URYWorkCoopSubsystem::CoopWindow(EWorkJobType Job)
{
	switch (Job)
	{
	case EWorkJobType::Woodcutting: return 8.f;
	case EWorkJobType::Mining:      return 10.f;
	case EWorkJobType::Farming:     return 15.f;
	case EWorkJobType::Fishing:
	default:                        return 40.f;	// a cast, a bite and a reel take a while
	}
}

void URYWorkCoopSubsystem::NoteWork(AController* Worker, EWorkJobType Job, const FVector& Location)
{
	UWorld* World = GetWorld();
	if (!Worker || !World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	Notes.RemoveAll([Now](const FWorkNote& N) { return !N.Worker.IsValid() || Now - N.Time > 60.0; });

	// one note per worker and job: the latest place and time
	for (FWorkNote& N : Notes)
	{
		if (N.Worker.Get() == Worker && N.Job == Job)
		{
			N.Location = Location;
			N.Time = Now;
			return;
		}
	}
	FWorkNote& N = Notes.AddDefaulted_GetRef();
	N.Worker = Worker;
	N.Job = Job;
	N.Location = Location;
	N.Time = Now;
}

AController* URYWorkCoopSubsystem::FindPartner(const AController* Worker, EWorkJobType Job, const FVector& Location, float Radius, float WindowSeconds) const
{
	const UWorld* World = GetWorld();
	if (!Worker || !World)
	{
		return nullptr;
	}
	const double Now = World->GetTimeSeconds();
	const float RadiusSq = Radius * Radius;
	for (const FWorkNote& N : Notes)
	{
		AController* Other = N.Worker.Get();
		if (!Other || Other == Worker || N.Job != Job || !Other->GetPawn())
		{
			continue;
		}
		if (Now - N.Time <= WindowSeconds && FVector::DistSquared(N.Location, Location) <= RadiusSq)
		{
			return Other;
		}
	}
	return nullptr;
}

bool URYWorkCoopSubsystem::NoteAndCheck(const UObject* WorldContext, AController* Worker, EWorkJobType Job, const FVector& Location, float Radius, float WindowSeconds, AController** OutPartner)
{
	URYWorkCoopSubsystem* Sub = Get(WorldContext);
	if (!Sub || !Worker)
	{
		return false;
	}
	AController* Partner = Sub->FindPartner(Worker, Job, Location, Radius, WindowSeconds);
	Sub->NoteWork(Worker, Job, Location);
	if (OutPartner)
	{
		*OutPartner = Partner;
	}
	return Partner != nullptr;
}

FString URYWorkCoopSubsystem::CoopSuffix(int32 Extra, const AController* Partner)
{
	FString Name;
	if (Partner && Partner->PlayerState)
	{
		Name = Partner->PlayerState->GetPlayerName();
	}
	return Name.IsEmpty()
		? FString::Printf(TEXT(" [CO-OP BONUSU! +%d]"), Extra)
		: FString::Printf(TEXT(" [CO-OP BONUSU! +%d, %s ile]"), Extra, *Name);
}
