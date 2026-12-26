// Rocket Yard - G-160: the part of ARocketSiteBase for more than one at the rig: the lever beside it (ARocketRigHelper), the work that is
// kept when the worker leaves, the noise in the silo with the tin cans that show it, and the hush (RocketHush.h).
#include "Escape/RocketSiteBase.h"

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketAssemblyRules.h"
#include "Escape/RocketRigHelper.h"
#include "GameFramework/GameStateBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketCrew
{
	// Site space (cm, +X towards the tunnel): the hidden door (ACaveSecretDoor of the map), the last bend of the tunnel before the silo
	const FVector HiddenDoor(1525.f, 0.f, 130.f);
	const FVector TunnelMouth(690.f, -45.f, 165.f);

	/** The others see the work at the rig at most this often (s) */
	constexpr double KeepInterval = 0.25;
	/** Seconds the worker's machine has to say that half of the work came loose */
	constexpr double SetbackGrace = 2.5;

	/** Where can i hangs on its line, rig space (Tools/Blender/build_rig_crew_g160.py: can_at) */
	FVector CanAt(int32 i)
	{
		// between the clamps of the plates, the board of the bolts and the dial
		static const float Along[] = { 31.f, 11.f, -9.f, -33.f, -45.f };
		const float Y = Along[FMath::Clamp(i, 0, static_cast<int32>(UE_ARRAY_COUNT(Along)) - 1)];
		return FVector(8.f, Y, 140.3f - 2.6f * (1.f - FMath::Square((Y + 7.f) / 45.f)));
	}
}

double ARocketSiteBase::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
}

void ARocketSiteBase::SpawnRigHelper()
{
	if (!HasAuthority() || !RigRoot || !GetWorld() || IsValid(RigHelper))
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	const FTransform& Rig = RigRoot->GetComponentTransform();
	RigHelper = GetWorld()->SpawnActor<ARocketRigHelper>(ARocketRigHelper::StaticClass(), FTransform(Rig.GetRotation(), Rig.TransformPosition(ARocketRigHelper::PlaceAtRig)), Params);
}

void ARocketSiteBase::SetRigWorker(APC_PrisonerController* Player)
{
	RigWorker = Player;
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (WorkerAtRig != Prisoner)
	{
		WorkerAtRig = Prisoner;
		ForceNetUpdate();
	}
}

// ---------------------------------------------------------------------------------------------------------- what is kept

void ARocketSiteBase::WorkParams(int32 Last, TArray<float>& Out) const
{
	// RYRocket::EParam. A task whose part is not here is not played: the work ends before it
	const FRocketCrewRow& Set = FRocketCrewRow::Get();
	const int32 Done = FMath::Clamp(GetStageTasksDone(), 0, TasksPerStage - 1);
	Out = { static_cast<float>(GetWorkStage()), static_cast<float>(Done), static_cast<float>(Last), Set.HelpSpeed, Set.HelpHeat, Set.HelpBand, static_cast<float>(Hush.Setbacks) };
	for (int32 i = 1; i <= TasksPerStage; ++i)
	{
		Out.Add(GetPartTask(GetWorkStage() * TasksPerStage + i) + 1.f); // G-173: each part has a task of its own
	}
	Out.Add(TaskLook);
	if (!IsFinished() && KeptWork.Part == PartsBuilt && KeptWork.Data.Num() == RYRocket::KeptSize(GetPartTask(PartsBuilt + 1)))
	{
		for (const uint8 V : KeptWork.Data)
		{
			Out.Add(V);
		}
	}
}

void ARocketSiteBase::ServerKeepWork(bool bLast)
{
	if (!HasAuthority() || !ServerWork)
	{
		return;
	}
	const double Now = FPlatformTime::Seconds();
	if (!bLast && Now - LastKept < RocketCrew::KeepInterval)
	{
		return;
	}
	LastKept = Now;
	if (bLast && ServerWork->LastSetback < Hush.Setbacks)
	{
		ServerWork->Setback(); // he left before his machine said so: it came loose all the same
	}
	FRocketKeptWork New;
	New.Part = static_cast<uint8>(PartsBuilt);
	if (PartsBuilt == WorkBuilt && !IsFinished() && ServerWork->Cur == GetStageTasksDone())
	{
		std::vector<uint8_t> Kept;
		ServerWork->Keep(Kept);
		New.Data.Append(Kept.data(), static_cast<int32>(Kept.size()));
	}
	if (bLast)
	{
		ServerWork.Reset();
	}
	if (New.Part != KeptWork.Part || New.Data != KeptWork.Data)
	{
		KeptWork = MoveTemp(New);
		OnRep_KeptWork(); // the listen-server host gets no OnRep
	}
}

void ARocketSiteBase::ServerForgetWork()
{
	KeptWork.Part = static_cast<uint8>(PartsBuilt);
	KeptWork.Data.Reset();
}

void ARocketSiteBase::SaveWork(TArray<uint8>& OutWork, int32& OutLook) const
{
	OutWork = KeptWork.Part == PartsBuilt ? KeptWork.Data : TArray<uint8>();
	OutLook = TaskLook;
}

void ARocketSiteBase::ApplyLoadedWork(const TArray<uint8>& InWork, int32 InLook)
{
	if (!HasAuthority() || InLook < 0)
	{
		return; // from an older save
	}
	TaskLook = static_cast<uint8>(FMath::Clamp(InLook, 0, 250)); // the kept work belongs to it
	bLookLoaded = true;
	OnRep_TaskLook();
	KeptWork.Part = static_cast<uint8>(PartsBuilt);
	KeptWork.Data = InWork;
	OnRep_KeptWork();
}

void ARocketSiteBase::OnRep_KeptWork()
{
	UpdateRig();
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
	if (ServerWork && IsValid(WorkerAtRig) && ServerWork->IsLoud() && WorkStart + ServerWork->Time() >= ListenStart + Set.Mercy)
	{
		return WorkerAtRig;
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
			if (bFirst && ServerWork && ServerWork->Outcome == 0)
			{
				// both copies of the work lose it at the same step: the worker's machine names it (RYRocket::InSetback)
				++Hush.Setbacks;
				SetbackDue = FPlatformTime::Seconds() + RocketCrew::SetbackGrace;
				ForceNetUpdate();
			}
			else if (bFirst && KeptWork.Data.Num() > 0)
			{
				// nobody is at the rig: what is kept there loses it
				TArray<float> Params;
				WorkParams(TasksPerStage, Params);
				RYRocket::FLogic Left;
				Left.Start(1, std::vector<float>(Params.GetData(), Params.GetData() + Params.Num()));
				Left.Setback();
				std::vector<uint8_t> Kept;
				Left.Keep(Kept);
				KeptWork.Data.Reset();
				KeptWork.Data.Append(Kept.data(), static_cast<int32>(Kept.size()));
				OnRep_KeptWork();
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
	if (Hush.Noise >= Old.Noise + 12 || (Hush.Phase == ERYHush::Steps && Old.Phase == ERYHush::Calm))
	{
		// a mistake: all of them jump
		for (int32 i = 0; i < NumCans; ++i)
		{
			CanSwing[i].Kick(FMath::FRandRange(160.f, 300.f));
			CanSway[i].Kick(FMath::FRandRange(-160.f, 160.f));
		}
		bCansStill = false;
		if (ShowsWorkHere() || bWorksHere)
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, NoiseCans[NumCans / 2]->GetComponentLocation(), 0.8f, 1.7f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, NoiseCans[1]->GetComponentLocation(), 0.5f, 1.9f);
		}
	}
}

void ARocketSiteBase::BuildCans()
{
	auto Part = [this](const FString& Name, const TCHAR* Asset)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(RigRoot);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Tactile/%s.%s"), Asset, Asset)).Object);
		C->SetCollisionProfileName(TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCastShadow(false);
		return C;
	};
	CanLine = Part(TEXT("CanLine"), TEXT("SM_Rig_CanLine"));
	for (int32 i = 0; i < NumCans; ++i)
	{
		UStaticMeshComponent* Can = Part(FString::Printf(TEXT("NoiseCan_%d"), i), TEXT("SM_Rig_TinCan"));
		Can->SetRelativeLocationAndRotation(RocketCrew::CanAt(i), FRotator(0.f, 73.f * i, 0.f));
		NoiseCans.Add(Can);
	}
}

void ARocketSiteBase::UpdateCans(float DeltaSeconds)
{
	// they hang still while he listens and while he is gone
	const float Loud = Hush.Phase == ERYHush::Calm ? Hush.Noise / 100.f : 0.f;
	if ((bCansStill && Loud <= 0.f) || NoiseCans.Num() < NumCans)
	{
		return;
	}
	CanTimer -= DeltaSeconds;
	if (Loud > 0.f && CanTimer <= 0.f)
	{
		// the louder it is, the more often and the harder one of them is shaken
		CanTimer = FMath::Lerp(0.4f, 0.06f, Loud) * FMath::FRandRange(0.7f, 1.3f);
		const int32 i = FMath::RandHelper(NumCans);
		const float Hard = FMath::Lerp(20.f, 320.f, Loud * Loud);
		CanSwing[i].Kick(FMath::FRandRange(-1.f, 1.f) * Hard);
		CanSway[i].Kick(FMath::FRandRange(-0.7f, 0.7f) * Hard);
		if (Loud > 0.2f && (ShowsWorkHere() || bWorksHere))
		{
			URYTactileFX::SoundThrottled(this, CanSound, 0.09f, nullptr, ERYProcSfx::Click, NoiseCans[i]->GetComponentLocation(), 0.12f + 0.45f * Loud, FMath::FRandRange(1.5f, 2.1f));
		}
	}
	bCansStill = Loud <= 0.f;
	for (int32 i = 0; i < NumCans; ++i)
	{
		// no two of them as heavy as each other
		CanSwing[i].Update(0.f, DeltaSeconds, 1.7f + 0.13f * i, 0.09f);
		CanSway[i].Update(0.f, DeltaSeconds, 1.9f - 0.09f * i, 0.09f);
		const float Swing = FMath::Clamp(CanSwing[i].Value, -5.f, 50.f); // the beam is behind them
		const float Sway = FMath::Clamp(CanSway[i].Value, -28.f, 28.f);
		bCansStill &= FMath::Abs(CanSwing[i].Value) + FMath::Abs(CanSway[i].Value) + 0.1f * (FMath::Abs(CanSwing[i].Velocity) + FMath::Abs(CanSway[i].Velocity)) < 0.3f;
		NoiseCans[i]->SetRelativeRotation(FQuat(FRotator(Swing, 0.f, Sway)) * FQuat(FRotator(0.f, 73.f * i, 0.f)));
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
				RigRoot ? RigRoot->GetComponentLocation() + FVector(0.f, 0.f, 90.f) : GetActorLocation());
			HushShow->Show(Hush.Phase, ServerNow() - Hush.Since);
		}
	}
	// whoever is in the silo holds his breath: the picture goes dark at the edges, most of all for the one at the rig
	DimTimer -= DeltaSeconds;
	const UGameInstance* Game = GetWorld() ? GetWorld()->GetGameInstance() : nullptr;
	const APlayerController* Local = Game ? Game->GetFirstLocalPlayerController(GetWorld()) : nullptr;
	ACH_Prisoner* Prisoner = Local ? Cast<ACH_Prisoner>(Local->GetPawn()) : nullptr;
	if (DimTimer <= 0.f && IsInSilo(Prisoner))
	{
		DimTimer = 0.1f;
		const bool bKnock = Hush.Phase == ERYHush::Knock;
		URYTactileFX::ScreenFlash(Prisoner, bKnock ? FLinearColor(0.5f, 0.12f, 0.08f) : FLinearColor(0.2f, 0.26f, 0.42f), bWorksHere ? 0.55f : 0.32f, 0.7f);
	}
}
