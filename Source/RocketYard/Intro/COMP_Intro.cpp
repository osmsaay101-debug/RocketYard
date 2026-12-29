#include "Intro/COMP_Intro.h"

#include "Core/COMP_PreGame.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PS_Prisoner.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Intro/IntroScene.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"

static TAutoConsoleVariable<int32> CVarIntro(
	TEXT("ry.Intro"),
	-1,
	TEXT("The arrival by ship before the first day. -1 = in a new game, but not when the game runs unattended (tests); 0 = never; 1 = always in a new game. Read by the server when the preparation ends."),
	ECVF_Default);

UCOMP_Intro::UCOMP_Intro()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = 0.1f;
}

UCOMP_Intro* UCOMP_Intro::Get(const UWorld* World)
{
	const AGS_IslandState* State = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	return State ? State->Intro.Get() : nullptr;
}

void UCOMP_Intro::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_Intro, bPlaying);
	DOREPLIFETIME(UCOMP_Intro, StartedAt);
	DOREPLIFETIME(UCOMP_Intro, Passengers);
	DOREPLIFETIME(UCOMP_Intro, Votes);
}

float UCOMP_Intro::GetSeconds() const
{
	const AGameStateBase* State = Cast<AGameStateBase>(GetOwner());
	return State ? static_cast<float>(State->GetServerWorldTimeSeconds() - StartedAt) : 0.f;
}

int32 UCOMP_Intro::CountHere() const
{
	int32 Here = 0;
	for (const FRYIntroPassenger& P : Passengers)
	{
		Here += IsValid(P.Who) && !P.Who->IsInactive() ? 1 : 0;
	}
	return Here;
}

bool UCOMP_Intro::Begin()
{
	AGS_IslandState* State = Cast<AGS_IslandState>(GetOwner());
	AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	const int32 Mode = CVarIntro.GetValueOnGameThread();
	if (bPlaying || !State || !State->HasAuthority() || !GM || GM->WasLoadedFromSave() || State->CurrentDay > 1 || (Mode >= 0 ? Mode == 0 : FApp::IsUnattended()))
	{
		return false;
	}
	Passengers.Reset();
	Votes.Reset();
	for (APlayerState* Who : State->PreGame->GetPlayers())
	{
		const APS_Prisoner* PS = Cast<APS_Prisoner>(Who);
		ACH_Prisoner* Body = PS ? Cast<ACH_Prisoner>(PS->GetPawn()) : nullptr;
		const int32 Cell = Body ? GM->FindCellNumber(Body) : 0;
		if (Cell > 0 && Passengers.Num() < RYIntro::MaxPassengers)
		{
			FRYIntroPassenger& P = Passengers.AddDefaulted_GetRef();
			P.Who = Who;
			P.Look = Body->GetAvatar();
			P.Cell = static_cast<uint8>(Cell);
		}
	}
	if (Passengers.Num() == 0)
	{
		return false;
	}
	bPlaying = true;
	bShut = false;
	StartedAt = State->GetServerWorldTimeSeconds();
	State->ForceNetUpdate();
	return true;
}

void UCOMP_Intro::ShutCells()
{
	if (bShut)
	{
		return;
	}
	bShut = true;
	if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
	{
		for (const FRYIntroPassenger& P : Passengers)
		{
			if (ACH_Prisoner* Body = IsValid(P.Who) ? Cast<ACH_Prisoner>(P.Who->GetPawn()) : nullptr)
			{
				GM->LockInNewcomer(Body);
			}
		}
	}
}

void UCOMP_Intro::Finish()
{
	if (!bPlaying || !GetOwner()->HasAuthority())
	{
		return;
	}
	ShutCells();
	bPlaying = false;
	if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
	{
		GM->StartFirstDay();
	}
	GetOwner()->ForceNetUpdate();
}

void UCOMP_Intro::Vote(const APlayerState* Who)
{
	if (bPlaying && Who && !HasVoted(Who) && Passengers.ContainsByPredicate([Who](const FRYIntroPassenger& P) { return P.Who == Who; }))
	{
		Votes.Add(Who);
		GetOwner()->ForceNetUpdate();
	}
}

void UCOMP_Intro::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!bPlaying)
	{
		return;
	}
	const RYIntro::FPlan Plan(Passengers.Num());
	const float Seconds = GetSeconds();
	if (GetOwner()->HasAuthority())
	{
		Votes.RemoveAll([](const TObjectPtr<const APlayerState>& Who) { return !IsValid(Who) || Who->IsInactive(); });
		if (Seconds >= Plan.ShutAt)
		{
			ShutCells(); // the doors one sees slam in the last picture are these
		}
		if (Seconds >= Plan.Total || Votes.Num() >= CountHere())
		{
			Finish();
			return;
		}
	}
	// The player of this machine may be known to the client a little later than the scene
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!Scene.IsValid() && PC && PC->IsLocalController() && PC->PlayerState && PC->GetPawn() && Seconds < Plan.Total - 3.f
		&& Passengers.ContainsByPredicate([PC](const FRYIntroPassenger& P) { return P.Who == PC->PlayerState; }))
	{
		Scene = AIntroScene::Start(this);
	}
}
