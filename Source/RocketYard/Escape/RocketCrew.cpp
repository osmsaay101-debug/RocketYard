// Rocket Yard - G-160: the part of ARocketSiteBase for the noise in the silo and the hush (RocketHush.h). G-219: the noise comes from the twelve
// places where parts are fitted (ARocketFitSpot); the tin can at each of them shows how loud it is.
#include "Escape/RocketSiteBase.h"

#include "Core/PC_PrisonerController.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketFitSpot.h"
#include "GameFramework/GameStateBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"

namespace RocketCrew
{
	// Site space (cm, +X towards the tunnel): the hidden door (ACaveSecretDoor of the map), the last bend of the tunnel before the silo
	const FVector HiddenDoor(1525.f, 0.f, 130.f);
	const FVector TunnelMouth(690.f, -45.f, 165.f);
}

double ARocketSiteBase::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
}

// ---------------------------------------------------------------------------------------------------------- server: noise and hush

bool ARocketSiteBase::IsInSilo(const AActor* Actor) const
{
	if (!Actor || !PadRoot)
	{
		return false;
	}
	const FVector To = Actor->GetActorLocation() - PadRoot->GetComponentLocation();
	return To.SizeSquared2D() < FMath::Square(FRocketCrewRow::Get().SiloRadius) && FMath::Abs(To.Z) < 1500.0;
}

void ARocketSiteBase::ServerNoise(float Loud)
{
	if (HasAuthority())
	{
		HushLogic.Make(ServerNow(), Loud);
	}
}

ACH_Prisoner* ARocketSiteBase::FindLoudest(const TArray<ACH_Prisoner*>& InSilo, const FRocketCrewRow& Set) const
{
	// The work: by the clock of the worker's own steps, the server's copy is up to 45 of them behind him
	for (TActorIterator<ARocketFitSpot> It(GetWorld()); It; ++It)
	{
		if (It->IsLoudSince(ListenStart + Set.Mercy))
		{
			return It->GetWorker();
		}
	}
	// A thing that flies: whoever stands next to it threw it
	TArray<FOverlapResult> Things;
	FCollisionObjectQueryParams Kinds;
	Kinds.AddObjectTypesToQuery(ECC_PhysicsBody);
	Kinds.AddObjectTypesToQuery(ECC_WorldDynamic);
	GetWorld()->OverlapMultiByObjectType(Things, PadRoot->GetComponentLocation(), FQuat::Identity, Kinds, FCollisionShape::MakeSphere(Set.SiloRadius),
		FCollisionQueryParams(SCENE_QUERY_STAT(RocketHushThings), false, this));
	for (const FOverlapResult& Hit : Things)
	{
		const AActor* Thing = Hit.GetActor();
		if (!Thing || Thing->IsA<APawn>() || Thing->GetAttachParentActor() || Thing->GetVelocity().SizeSquared() < FMath::Square(Set.ThrowSpeed))
		{
			continue;
		}
		ACH_Prisoner* Nearest = nullptr;
		for (ACH_Prisoner* Prisoner : InSilo)
		{
			if (!Nearest || FVector::DistSquared(Prisoner->GetActorLocation(), Thing->GetActorLocation()) < FVector::DistSquared(Nearest->GetActorLocation(), Thing->GetActorLocation()))
			{
				Nearest = Prisoner;
			}
		}
		if (Nearest)
		{
			return Nearest;
		}
	}
	// The fastest pair of feet
	ACH_Prisoner* Runner = nullptr;
	double Fastest = Set.RunSpeed;
	for (ACH_Prisoner* Prisoner : InSilo)
	{
		const double Speed = Prisoner->IsSeated() ? 0.0 : Prisoner->GetVelocity().Size2D();
		if (Speed > Fastest)
		{
			Fastest = Speed;
			Runner = Prisoner;
		}
	}
	return Runner;
}

void ARocketSiteBase::ServerTickHush(float DeltaSeconds)
{
	const FRocketCrewRow& Set = FRocketCrewRow::Get();
	const double Now = ServerNow();
	TArray<ACH_Prisoner*> InSilo;
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		ACH_Prisoner* Prisoner = It->IsValid() ? Cast<ACH_Prisoner>((*It)->GetPawn()) : nullptr;
		if (IsInSilo(Prisoner))
		{
			InSilo.Add(Prisoner);
		}
	}
	auto Tell = [&InSilo](const TCHAR* Text, ENotifySeverity Severity)
	{
		for (const ACH_Prisoner* Prisoner : InSilo)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
			}
		}
	};

	switch (HushLogic.Step(Now, DeltaSeconds, InSilo.Num() > 0, !bLaunchCountdownActive && !bHasLaunched, Set))
	{
	case ERYHushNews::Steps:
		Tell(TEXT("SUS! Kapının ardında gardiyan var. Kıpırdama!"), ENotifySeverity::Warning);
		break;
	case ERYHushNews::Listen:
		ListenStart = FPlatformTime::Seconds();
		break;
	case ERYHushNews::Quiet:
		if (HushLogic.bHeard)
		{
			Tell(TEXT("Gardiyan vazgeçip gitti."), ENotifySeverity::Info);
			break;
		}
		for (ACH_Prisoner* Prisoner : InSilo)
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				Stash->ReduceSuspicion(Set.QuietRelief);
			}
		}
		Tell(TEXT("Gardiyan gitti. Şüphe azaldı."), ENotifySeverity::Success);
		break;
	default:
		break;
	}

	if (HushLogic.Listens(Now, Set))
	{
		if (const ACH_Prisoner* Loud = FindLoudest(InSilo, Set))
		{
			const bool bFirst = !HushLogic.bHeard;
			HushLogic.Hear(Now, Set);
			for (ACH_Prisoner* Prisoner : InSilo)
			{
				if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
				{
					Stash->AddSuspicion(Prisoner == Loud ? Set.HeardLoudest : Set.HeardOthers);
				}
			}
			Tell(TEXT("Gardiyan duydu! Şüphe arttı."), ENotifySeverity::Danger);
			for (TActorIterator<ARocketFitSpot> It(GetWorld()); It && bFirst; ++It)
			{
				if (It->GetWorker() == Loud)
				{
					It->ServerSetback(); // he jumps: what he did last comes loose
					break;
				}
			}
		}
	}
	PublishHush();
}

void ARocketSiteBase::PublishHush()
{
	const FRocketHushState Old = Hush;
	const float Share = FMath::Clamp(HushLogic.Noise / FMath::Max(1.f, FRocketCrewRow::Get().NoiseFull), 0.f, 1.f);
	Hush.Noise = static_cast<uint8>(FMath::RoundToInt32(Share * 25.f) * 4); // in steps of 4: not a word over the net for every clank
	Hush.Phase = HushLogic.Phase;
	Hush.bHeard = HushLogic.bHeard;
	Hush.Since = HushLogic.Since;
	if (Hush.Phase != Old.Phase || Hush.Since != Old.Since)
	{
		ForceNetUpdate();
	}
	else if (Hush.Noise == Old.Noise)
	{
		return;
	}
	OnRep_Hush(Old); // the listen-server host gets no OnRep
}

// ---------------------------------------------------------------------------------------------------------- every machine: what it looks like

void ARocketSiteBase::OnRep_Hush(const FRocketHushState& Old)
{
	if (Hush.Phase != Old.Phase && IsValid(HushShow))
	{
		HushShow->Show(Hush.Phase, ServerNow() - Hush.Since);
	}
	// the cans at the places where parts hang: a mistake makes them jump
	const bool bJump = Hush.Noise >= Old.Noise + 12 || (Hush.Phase == ERYHush::Steps && Old.Phase == ERYHush::Calm);
	for (TActorIterator<ARocketFitSpot> It(GetWorld()); It; ++It)
	{
		It->ShowNoise(GetNoise(), bJump);
	}
}

void ARocketSiteBase::UpdateHushView(float DeltaSeconds)
{
	if (!IsHushed())
	{
		DimTimer = 0.f;
		return;
	}
	if (!IsValid(HushShow) && GetWorld())
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Params.ObjectFlags |= RF_Transient;
		HushShow = GetWorld()->SpawnActor<ARocketHushShow>(ARocketHushShow::StaticClass(), GetActorTransform(), Params);
		if (HushShow)
		{
			const FTransform& Here = GetActorTransform();
			HushShow->Setup(Here.TransformPosition(RocketCrew::HiddenDoor), Here.TransformPosition(RocketCrew::TunnelMouth),
				PadRoot->GetComponentLocation() + FVector(0.f, 0.f, 120.f));
			HushShow->Show(Hush.Phase, ServerNow() - Hush.Since);
		}
	}
	// whoever is in the silo holds his breath: the picture goes dark at the edges, most of all for the one at work
	DimTimer -= DeltaSeconds;
	const UGameInstance* Game = GetWorld() ? GetWorld()->GetGameInstance() : nullptr;
	const APlayerController* Local = Game ? Game->GetFirstLocalPlayerController(GetWorld()) : nullptr;
	ACH_Prisoner* Prisoner = Local ? Cast<ACH_Prisoner>(Local->GetPawn()) : nullptr;
	if (DimTimer <= 0.f && IsInSilo(Prisoner))
	{
		DimTimer = 0.1f;
		const bool bKnock = Hush.Phase == ERYHush::Knock;
		const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
		const bool bWorks = Tactile && Tactile->GetLocalTask();
		URYTactileFX::ScreenFlash(Prisoner, bKnock ? FLinearColor(0.5f, 0.12f, 0.08f) : FLinearColor(0.2f, 0.26f, 0.42f), bWorks ? 0.55f : 0.32f, 0.7f);
	}
}
