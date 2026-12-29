#include "Core/RYTestLibrary.h"
#include "Player/ItemPickupActor.h"
#include "ProfilingDebugging/MiscTrace.h"
#include "RenderTimer.h"
#include "AudioDevice.h"
#include "AudioThread.h"
#include "DynamicRHI.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "TimerManager.h"
#include "Misc/OutputDeviceNull.h"
#include "Blueprint/UserWidget.h"
#include "Components/Button.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "EngineUtils.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "GameFramework/GameStateBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_Stamina.h"
#include "Player/COMP_PrisonerTools.h"
#include "InputCoreTypes.h"
#include "Net/VoiceConfig.h"
#include "InputKeyEventArgs.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CaveOddity.h"
#include "Activities/SolitaryCell.h"
#include "Escape/RocketSiteBase.h"
#include "WorkStations/FishSurgery.h"
#include "WorkStations/SeaCatch.h"
#include "WorkStations/FishingBobber.h"
#include "Player/COMP_SeaJunk.h"
#include "Animation/ABP_Prisoner.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Core/RYUseKeys.h"
#include "AIController.h"
#include "Camera/CameraComponent.h"
#include "Player/RYFirstPersonHands.h"
#include "Props/GymWeight.h"
#include "Props/SportsBall.h"

void URYTestLibrary::ClickLater(UButton* Button)
{
#if !UE_BUILD_SHIPPING
	if (UWorld* World = Button ? Button->GetWorld() : nullptr)
	{
		RunLater(World, 0.f, [Weak = TWeakObjectPtr<UButton>(Button)]()
		{
			if (UButton* Clicked = Weak.Get())
			{
				Clicked->OnClicked.Broadcast();
			}
		});
	}
#endif
}

void URYTestLibrary::PressGameKey(APlayerController* Player, FName KeyName)
{
#if !UE_BUILD_SHIPPING
	if (UWorld* World = Player ? Player->GetWorld() : nullptr)
	{
		for (const EInputEvent Event : { IE_Pressed, IE_Released })
		{
			RunLater(World, Event == IE_Pressed ? 0.f : 0.1f, [Weak = TWeakObjectPtr<APlayerController>(Player), KeyName, Event]()
			{
				if (APlayerController* PC = Weak.Get())
				{
					PC->InputKey(FInputKeyEventArgs(nullptr, INPUTDEVICEID_NONE, FKey(KeyName), Event, FPlatformTime::Cycles64()));
				}
			});
		}
	}
#endif
}

void URYTestLibrary::PressKeyOn(UUserWidget* Target, FName KeyName)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, 0.f, [WeakTarget = TWeakObjectPtr<UUserWidget>(Target), KeyName]()
	{
		if (UUserWidget* Widget = WeakTarget.Get())
		{
			const TSharedRef<SWidget> Slate = Widget->TakeWidget();
			const FKeyEvent Event(FKey(KeyName), FModifierKeysState(), 0, false, 0, 0);
			Slate->OnKeyDown(Slate->GetTickSpaceGeometry(), Event);
			Slate->OnKeyUp(Slate->GetTickSpaceGeometry(), Event);
		}
	});
#endif
}

void URYTestLibrary::RunLater(UWorld* World, float DelaySeconds, TFunction<void()>&& Fn)
{
#if !UE_BUILD_SHIPPING
	const FTimerDelegate Call = FTimerDelegate::CreateLambda(MoveTemp(Fn));
	if (DelaySeconds <= 0.f)
	{
		World->GetTimerManager().SetTimerForNextTick(Call);
	}
	else
	{
		FTimerHandle Handle;
		World->GetTimerManager().SetTimer(Handle, Call, DelaySeconds, false);
	}
#endif
}

void URYTestLibrary::CallBoatsForTest(UObject* WorldContext, const TArray<FName>& BoatIds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	if (!IslandState || !IslandState->HasAuthority())
	{
		return;
	}
	IslandState->ActiveNightBoatIds = BoatIds;
	for (TActorIterator<APirateBoatBase> It(World); It; ++It)
	{
		It->SetPresentTonight(BoatIds.Contains(It->GetBoatId()));
	}
	for (TActorIterator<ABlackMarketShipBase> It(World); It; ++It)
	{
		It->SetTonight(BoatIds.Contains(AGS_IslandState::BlackMarketBoatId()));
	}
	for (TActorIterator<ACasinoShipBase> It(World); It; ++It)
	{
		It->SetTonight(BoatIds.Contains(AGS_IslandState::CasinoBoatId()));
	}
#endif
}

void URYTestLibrary::CallLater(UObject* Target, const FString& Command, float DelaySeconds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, DelaySeconds, [WeakTarget = TWeakObjectPtr<UObject>(Target), Command]()
	{
		if (UObject* Obj = WeakTarget.Get())
		{
			FOutputDeviceNull Ar;
			if (!Obj->CallFunctionByNameWithArguments(*Command, Ar, nullptr, true))
			{
				UE_LOG(LogTemp, Warning, TEXT("RYTest CallLater failed: %s on %s"), *Command, *Obj->GetName());
			}
		}
	});
#endif
}

void URYTestLibrary::PressUseKey(UCOMP_PrisonerInteraction* Hands)
{
#if !UE_BUILD_SHIPPING
	if (UWorld* World = Hands ? Hands->GetWorld() : nullptr)
	{
		RunLater(World, 0.f, [Weak = TWeakObjectPtr<UCOMP_PrisonerInteraction>(Hands)]()
		{
			if (UCOMP_PrisonerInteraction* H = Weak.Get())
			{
				ERYUse Use;
				H->FindUse(Use);
				H->Server_TryInteract(RYUseKeys::IsHoldKey(Use));
			}
		});
	}
#endif
}

AActor* URYTestLibrary::SpawnActorForTest(UObject* WorldContext, TSubclassOf<AActor> Class, FVector Location, FRotator Rotation)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || !Class)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World->SpawnActor<AActor>(Class, Location, Rotation, Params);
#else
	return nullptr;
#endif
}

void URYTestLibrary::MoveLater(AActor* Target, FVector Location, float DelaySeconds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, DelaySeconds, [WeakTarget = TWeakObjectPtr<AActor>(Target), Location]()
	{
		if (AActor* Actor = WeakTarget.Get())
		{
			Actor->SetActorLocation(Location, false, nullptr, ETeleportType::TeleportPhysics);
		}
	});
#endif
}

void URYTestLibrary::SendMiniGameInputLater(APC_PrisonerController* Player, APrisonMiniGameActor* Source, int32 Value)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Player ? Player->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, 0.f, [WeakPlayer = TWeakObjectPtr<APC_PrisonerController>(Player), WeakSource = TWeakObjectPtr<APrisonMiniGameActor>(Source), Value]()
	{
		if (APC_PrisonerController* P = WeakPlayer.Get())
		{
			P->Server_MiniGameInput(WeakSource.Get(), Value);
		}
	});
#endif
}

void URYTestLibrary::OfferContrabandLater(APC_PrisonerController* Player, const FInventoryItemData& Item)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Player ? Player->GetWorld() : nullptr;
	if (!World || !Player->HasAuthority())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPlayer = TWeakObjectPtr<APC_PrisonerController>(Player), Item]()
	{
		if (APC_PrisonerController* P = WeakPlayer.Get())
		{
			P->OfferContrabandFind(Item, nullptr);
		}
	});
#endif
}

void URYTestLibrary::RebuildWidgetWithLateGameState(UUserWidget* Widget, float HideSeconds)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Widget ? Widget->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	RunLater(World, 0.f, [WeakWidget = TWeakObjectPtr<UUserWidget>(Widget), HideSeconds]()
	{
		UUserWidget* W = WeakWidget.Get();
		UWorld* Wld = W ? W->GetWorld() : nullptr;
		if (!Wld)
		{
			return;
		}
		TWeakObjectPtr<AGameStateBase> Saved = Wld->GetGameState();
		Wld->SetGameState(nullptr);
		W->RemoveFromParent();
		W->AddToViewport(0);
		RunLater(Wld, HideSeconds, [WeakWorld = TWeakObjectPtr<UWorld>(Wld), Saved]()
		{
			if (UWorld* Back = WeakWorld.Get())
			{
				if (!Back->GetGameState() && Saved.IsValid())
				{
					Back->SetGameState(Saved.Get());
				}
			}
		});
	});
#endif
}

void URYTestLibrary::PressPrimaryUseLater(ACH_Prisoner* Prisoner, bool bPressed)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || !Prisoner->IsLocallyControlled())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPrisoner = TWeakObjectPtr<ACH_Prisoner>(Prisoner), bPressed]()
	{
		ACH_Prisoner* P = WeakPrisoner.Get();
		UCOMP_PrisonerTools* Tools = P ? P->GetToolsComponent() : nullptr;
		if (Tools)
		{
			if (bPressed)
			{
				Tools->HandlePrimaryUse();
			}
			else
			{
				Tools->HandlePrimaryUseRelease();
			}
		}
	});
#endif
}

void URYTestLibrary::ExhaustStaminaLater(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || !Prisoner->HasAuthority())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPrisoner = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
	{
		if (ACH_Prisoner* P = WeakPrisoner.Get())
		{
			if (UCOMP_Stamina* Stamina = P->GetStaminaComponent())
			{
				for (int32 i = 0; i < 100 && Stamina->TryConsumeJump(); ++i)
				{
				}
			}
		}
	});
#endif
}

void URYTestLibrary::PressSecondaryUseLater(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || !Prisoner->IsLocallyControlled())
	{
		return;
	}
	RunLater(World, 0.f, [WeakPrisoner = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
	{
		ACH_Prisoner* P = WeakPrisoner.Get();
		if (UCOMP_PrisonerTools* Tools = P ? P->GetToolsComponent() : nullptr)
		{
			Tools->HandleSecondaryUse();
		}
	});
#endif
}

AActor* URYTestLibrary::SpawnLiveFishForTest(ACH_Prisoner* Caster, FVector Location)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Caster ? Caster->GetWorld() : nullptr;
	if (!World || !Caster->HasAuthority())
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACaughtSeaActor* Fish = World->SpawnActor<ACaughtSeaActor>(ACaughtSeaActor::StaticClass(), Location, FRotator::ZeroRotator, Params);
	if (Fish)
	{
		// lands where it starts; the sea is far off so it does not flop away during the test
		Fish->InitCatch(ESeaCatchType::Mackerel, Location, Location, Location + FVector(20000.f, 0.f, 0.f), Location.Z - 500.f, Caster);
	}
	return Fish;
#else
	return nullptr;
#endif
}

void URYTestLibrary::GiveFishForTest(ACH_Prisoner* Prisoner, FName Kind, float Kg, bool bWithGem)
{
#if !UE_BUILD_SHIPPING
	if (!Prisoner || !Prisoner->HasAuthority())
	{
		return;
	}
	ESeaCatchType Type = ESeaCatchType::Mackerel;
	for (int32 i = 0; i < static_cast<int32>(ESeaCatchType::Count); ++i)
	{
		Type = FRYSeaCatch::RowName(static_cast<ESeaCatchType>(i)) == Kind ? static_cast<ESeaCatchType>(i) : Type;
	}
	FInventoryItemData Fish = FRYSeaCatch::FishItem(Type, Kg);
	for (int32 Try = 0; Try < 500; ++Try)
	{
		TArray<FInventoryItemData> Gems;
		FRYSeaCatch::RollGems(Fish, Gems);
		if ((Gems.Num() > 0) == bWithGem)
		{
			break;
		}
		Fish = FRYSeaCatch::FishItem(Type, Kg);
	}
	RunLater(Prisoner->GetWorld(), 0.f, [Who = TWeakObjectPtr<ACH_Prisoner>(Prisoner), Fish]()
	{
		if (ACH_Prisoner* P = Who.Get())
		{
			ACaveOddity::GiveGoods(P, Fish, true);
		}
	});
#endif
}

FVector URYTestLibrary::SwimForTest(ACH_Prisoner* Angler, FVector Hook)
{
	FVector Out(1.0e6, -1.0e6, 0.0);
#if !UE_BUILD_SHIPPING
	const UWorld* World = Angler ? Angler->GetWorld() : nullptr;
	if (!World)
	{
		return Out;
	}
	const FVector Me = Angler->GetActorLocation();
	const double Feet = Me.Z - Angler->GetSimpleCollisionHalfHeight();
	FVector Edge = Me + (Hook - Me).GetSafeNormal2D() * 95.0;
	Edge.Z = FMath::Max3(Hook.Z, Feet - 60.0, AFishingBobber::GroundAt(World, Edge, Feet + 120.0) + 6.0);
	const FVector Beside = FVector::CrossProduct(FVector::UpVector, (Hook - Edge).GetSafeNormal2D()) * 28.0;
	for (const float Side : { -1.f, -0.5f, 0.f, 0.5f, 1.f })
	{
		for (const float Depth : { 0.f, 1.f })
		{
			FVector Before = Hook;
			for (int32 i = 0; i <= 200; ++i)
			{
				// As in the game, at 30 frames a second: a fish that comes in within seven seconds
				const FVector At = AFishingBobber::SwimOn(World, Before, AFishingBobber::SwimAt(World, Hook, Edge, i / 200.f, Side * FMath::Min(1.f, i / 20.f), Depth, 24.f), Hook.Z, 24.f, 1.f / 30.f);
				Out.X = FMath::Min(Out.X, At.Z - AFishingBobber::FloorAt(World, At, Hook.Z, FMath::Max(Hook.Z, Edge.Z) + 130.0, Beside));
				Out.Y = i <= 20 ? FMath::Max(Out.Y, At.Z - Hook.Z) : Out.Y;
				Out.Z = i > 0 ? FMath::Max(Out.Z, FVector::Dist(At, Before)) : Out.Z;
				Before = At;
			}
		}
	}
#endif
	return Out;
}

void URYTestLibrary::PutBootOnForTest(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	if (UCOMP_SeaJunk* On = Prisoner && Prisoner->HasAuthority() ? UCOMP_SeaJunk::Of(Prisoner) : nullptr)
	{
		On->PutOn(ECaveOddity::YellowBoot);
	}
#endif
}

void URYTestLibrary::SpeakForTest(ACH_Prisoner* Prisoner, float Seconds)
{
#if !UE_BUILD_SHIPPING
	UVOIPTalker* Talker = Prisoner ? Prisoner->FindComponentByClass<UVOIPTalker>() : nullptr;
	if (Talker && Seconds > 0.f)
	{
		Talker->OnAudioComponentEnvelopeValue(nullptr, FMath::FRandRange(0.2f, 0.6f)); // as the voice engine does
		RunLater(Prisoner->GetWorld(), 0.05f, [Weak = TWeakObjectPtr<ACH_Prisoner>(Prisoner), Seconds]() { SpeakForTest(Weak.Get(), Seconds - 0.05f); });
	}
#endif
}

float URYTestLibrary::GetJunkPaceForTest(const ACH_Prisoner* Prisoner)
{
	return UCOMP_SeaJunk::PaceOf(Prisoner);
}

void URYTestLibrary::PressDropKeyLater(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	if (Prisoner)
	{
		RunLater(Prisoner->GetWorld(), 0.f, [Who = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
		{
			if (Who.IsValid())
			{
				Who->GetCarryComponent()->HandleDropKey();
			}
		});
	}
#endif
}

void URYTestLibrary::PressInteractLater(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	if (Prisoner)
	{
		RunLater(Prisoner->GetWorld(), 0.f, [Who = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
		{
			if (Who.IsValid())
			{
				Who->GetInteractionComponent()->HandleInteract();
			}
		});
	}
#endif
}

FVector4 URYTestLibrary::GetUnitTimesMs()
{
	const auto Ms = [](uint32 Cycles) { return static_cast<double>(FPlatformTime::ToMilliseconds(Cycles)); };
	return FVector4(Ms(GGameThreadTime), Ms(GRenderThreadTime), Ms(GRHIThreadTime), Ms(RHIGetGPUFrameCycles(0)));
}

float URYTestLibrary::GetGameVolume(UObject* WorldContext)
{
	float Volume = -1.f;
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (FAudioDeviceHandle Device = World ? World->GetAudioDevice() : FAudioDeviceHandle())
	{
		FAudioDevice* Audio = Device.GetAudioDevice();
		FAudioThread::RunCommandOnAudioThread([Audio, &Volume]() { Volume = Audio->GetTransientPrimaryVolume(); });
		FAudioCommandFence Fence;
		Fence.BeginFence();
		Fence.Wait();
	}
	return Volume;
}

void URYTestLibrary::TraceRegion(const FString& Name, bool bBegin)
{
#if !UE_BUILD_SHIPPING
	if (bBegin)
	{
		TRACE_BEGIN_REGION(*Name);
	}
	else
	{
		TRACE_END_REGION(*Name);
	}
#endif
}

FRYPrisonerRecord URYTestLibrary::RestoreOldBagForTest(ACH_Prisoner* Prisoner, const TArray<FInventoryItemData>& Basket, const TArray<FInventoryItemData>& Stash)
{
	FRYPrisonerRecord Now;
#if !UE_BUILD_SHIPPING
	APS_Prisoner* PS = Prisoner && Prisoner->HasAuthority() ? Prisoner->GetPlayerState<APS_Prisoner>() : nullptr;
	AGM_PrisonIsland* GM = PS ? Prisoner->GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	if (GM)
	{
		FRYPrisonerRecord Old = PS->BuildRecord(Prisoner->GetStashComponent());
		Old.LegalBasket = Basket;
		Old.SecretStash = Stash;
		PS->SetPendingRecord(Old);
		GM->RestorePrisoner(Prisoner);
		Now = PS->BuildRecord(Prisoner->GetStashComponent());
	}
#endif
	return Now;
}

void URYTestLibrary::DragOn(UUserWidget* Target, UWidget* From, UWidget* To)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = Target && From ? Target->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	const auto Middle = [](const UWidget* Of) { return FVector2D(Of->GetCachedGeometry().LocalToAbsolute(Of->GetCachedGeometry().GetLocalSize() * 0.5f)); };
	const FVector2D A = Middle(From);
	const FVector2D B = To ? Middle(To) : FVector2D(Target->GetCachedGeometry().LocalToAbsolute(FVector2D(4.0, 4.0)));
	RunLater(World, 0.f, [WeakTarget = TWeakObjectPtr<UUserWidget>(Target), A, B]()
	{
		if (UUserWidget* Widget = WeakTarget.Get())
		{
			const TSharedRef<SWidget> Slate = Widget->TakeWidget();
			const FGeometry Where = Slate->GetCachedGeometry();
			const FModifierKeysState NoKeys;
			const TSet<FKey> Held = { EKeys::LeftMouseButton };
			Slate->OnPreviewMouseButtonDown(Where, FPointerEvent(0, A, A, Held, EKeys::LeftMouseButton, 0.f, NoKeys));
			Slate->OnMouseMove(Where, FPointerEvent(0, B, A, Held, EKeys::Invalid, 0.f, NoKeys));
			Slate->OnMouseButtonUp(Where, FPointerEvent(0, B, B, TSet<FKey>(), EKeys::LeftMouseButton, 0.f, NoKeys));
		}
	});
#endif
}

AActor* URYTestLibrary::DropItemForTest(UObject* WorldContext, const FInventoryItemData& Item, FVector Location)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	AItemPickupActor* Pickup = World->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), Location, FRotator::ZeroRotator, Params);
	if (Pickup)
	{
		Pickup->InitDroppedItem(Item, false, FVector(0.f, 0.f, 50.f));
	}
	return Pickup;
#else
	return nullptr;
#endif
}

AActor* URYTestLibrary::PopBasketForTest(UObject* WorldContext, int32 Corn, FVector Where, int32 Level)
{
#if !UE_BUILD_SHIPPING
	if (ACaveOddity* Basket = WorldContext ? ACaveOddity::PopBasket(WorldContext->GetWorld(), Corn, Where, Level) : nullptr)
	{
		Basket->DispatchBeginPlay();
		Basket->SetActorLocationAndRotation(Where, FRotator::ZeroRotator);
		UE_LOG(LogTemp, Warning, TEXT("VV basket of level %d: %d corn in it, room for %d more"), Level, Basket->GetInside(), Basket->GetBasketRoom());
		return Basket;
	}
#endif
	return nullptr;
}

void URYTestLibrary::SetToolLevelsForTest(ACH_Prisoner* Prisoner, const TArray<int32>& Levels)
{
#if !UE_BUILD_SHIPPING
	if (Prisoner)
	{
		Prisoner->GetToolsComponent()->RestoreLevels(Levels); // four or six of them are read as a save from before G-91
	}
#endif
}

bool URYTestLibrary::DressForTest(USkeletalMeshComponent* Body, FName Preset, const FRYAvatarPresetRow& Row)
{
#if WITH_EDITOR
	UWorld* World = Body ? Body->GetWorld() : nullptr;
	if (World && !World->IsGameWorld() && Body->GetOwner() && UCOMP_Avatar::BodyMesh())
	{
		UCOMP_Avatar* Avatar = UCOMP_Avatar::Of(Body);
		if (!Avatar)
		{
			Avatar = NewObject<UCOMP_Avatar>(Body->GetOwner(), NAME_None, RF_Transient);
			Avatar->SetLeader(Body, true);
			Avatar->RegisterComponent();
		}
		if (URYFirstPersonHands* Hands = Body->GetOwner()->FindComponentByClass<URYFirstPersonHands>())
		{
			Avatar->SetOwnHands(Hands);
		}
		const bool bDressed = Avatar->Wear(Preset.IsNone() ? FRYAvatarTables::FromRow(Row) : FRYAvatarTables::Preset(Preset));
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Body->GetOwner()))
		{
			Prisoner->WearHeadlampOf(*Avatar); // G-167: where the game puts it
		}
		return bDressed;
	}
#endif
	return false;
}

void URYTestLibrary::GiveToolsForTest(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	if (Prisoner)
	{
		Prisoner->GetToolsComponent()->GiveTools(UCOMP_PrisonerTools::AllTools);
	}
#endif
}

AActor* URYTestLibrary::PopFindForTest(UObject* WorldContext, FName Row, FVector Where, int32 Wear)
{
#if !UE_BUILD_SHIPPING
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (ACaveOddity* Find = World ? ACaveOddity::Pop(World, Row, Where, FVector::ZeroVector) : nullptr)
	{
		Find->SetWear(Wear);
		return Find;
	}
#endif
	return nullptr;
}

TArray<FString> URYTestLibrary::ListPiecesForTest(UObject* WorldContext)
{
	TArray<FString> Out;
#if !UE_BUILD_SHIPPING
	for (TActorIterator<ACaveOddity> It(WorldContext ? WorldContext->GetWorld() : nullptr); It; ++It)
	{
		FInventoryItemData Goods;
		It->AsGoods(Goods);
		Out.Add(FString::Printf(TEXT("%s %d %d %d %s %s %.2f %s"), *It->GetRow().ToString(), It->IsLoot() ? 1 : 0, It->GetLootLuck(), It->GetWear(), *Goods.ItemId.ToString(),
			*Goods.Variant.ToString(), Goods.WeightKg, *It->GetActorLocation().ToCompactString()));
	}
#endif
	return Out;
}

FString URYTestLibrary::RecordForTest(ACH_Prisoner* Prisoner, bool bFill)
{
	FString Out;
#if !UE_BUILD_SHIPPING
	APS_Prisoner* PS = Prisoner && Prisoner->HasAuthority() ? Prisoner->GetPlayerState<APS_Prisoner>() : nullptr;
	AGM_PrisonIsland* GM = PS ? Prisoner->GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	if (!GM)
	{
		return Out;
	}
	FRYPrisonerRecord Now = PS->BuildRecord(Prisoner->GetStashComponent());
	if (bFill)
	{
		Now.bHasXRayProofBag = Now.bHasSoilVacuum = Now.bHasChainSaw = Now.bHasFishingNet = Now.bHasFeltSoles = Now.bHasPass = true;
		Now.OwnedTools = 0xFF;
		for (int32& Level : Now.ToolLevels)
		{
			Level = 2;
		}
		FRYPocketPack Pack;
		Pack.Brand = TEXT("Maltepe"); // DT_Canteen
		Pack.Count = 13;
		Pack.PackSize = 20;
		Now.Cigarettes = { Pack };
		int32 Value = 3;
		for (TFieldIterator<FIntProperty> It(FRYMatchStats::StaticStruct()); It; ++It)
		{
			It->SetPropertyValue_InContainer(&Now.Stats, Value++);
		}
		FInventoryItemData Fish = FRYSeaCatch::FishItem(static_cast<ESeaCatchType>(0), 1.75f);
		Fish.bWeighed = true;
		Fish.GemSeed = 4711;
		Fish.Quantity = 1;
		Now.SecretStash = { Fish };
		PS->Stats = Now.Stats; // as AGM_PrisonIsland::AttachRecord does
		PS->SetPendingRecord(Now);
		GM->RestorePrisoner(Prisoner);
		Now = PS->BuildRecord(Prisoner->GetStashComponent());
	}
	FRYPrisonerRecord::StaticStruct()->ExportText(Out, &Now, nullptr, nullptr, PPF_None, nullptr);
#endif
	return Out;
}

int32 URYTestLibrary::LockUpForTest(ACH_Prisoner* Prisoner, int32 Number)
{
#if !UE_BUILD_SHIPPING
	APS_Prisoner* PS = Prisoner ? Prisoner->GetPlayerState<APS_Prisoner>() : nullptr;
	AGM_PrisonIsland* GM = PS ? Prisoner->GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	if (GM)
	{
		FEditorScriptExecutionGuard Guard;
		for (TActorIterator<ASolitaryCell> It(Prisoner->GetWorld()); Number > 0 && It; ++It)
		{
			if (It->GetTimeLeft(Prisoner) > 0.f)
			{
				It->OpenForTest();
			}
		}
		PS->CellNumber = Number > 0 ? Number : PS->CellNumber;
		GM->SendToSolitary(Prisoner);
		return PS->CellNumber;
	}
#endif
	return 0;
}

float URYTestLibrary::GetSolitaryLeftForTest(ACH_Prisoner* Prisoner)
{
#if !UE_BUILD_SHIPPING
	for (TActorIterator<ASolitaryCell> It(Prisoner ? Prisoner->GetWorld() : nullptr); It; ++It)
	{
		if (const float Left = It->GetTimeLeft(Prisoner); Left > 0.f)
		{
			return Left;
		}
	}
#endif
	return 0.f;
}

FString URYTestLibrary::RocketWorkForTest(UObject* WorldContext, int32 Hang, const TArray<uint8>& Put, int32 Look)
{
	FString Out;
#if !UE_BUILD_SHIPPING
	for (TActorIterator<ARocketSiteBase> It(WorldContext ? WorldContext->GetWorld() : nullptr); It; ++It)
	{
		if (Hang > 0)
		{
			FRYSavedFit Fit;
			Fit.Number = static_cast<uint8>(Hang);
			Fit.Work = Put;
			It->ApplyLoadedWork({ Fit }, Look);
		}
		TArray<FRYSavedFit> Fits;
		int32 Its = 0;
		It->SaveWork(Fits, Its);
		Out = FString::Printf(TEXT("%d:"), Its);
		for (const FRYSavedFit& Fit : Fits)
		{
			Out += FString::Printf(TEXT(" #%d"), Fit.Number);
			for (const uint8 V : Fit.Work)
			{
				Out += FString::Printf(TEXT(" %d"), V);
			}
		}
		break;
	}
#endif
	return Out;
}

void URYTestLibrary::OrderRocketPartForTest(UObject* WorldContext, FName PartId, bool bTonight)
{
#if !UE_BUILD_SHIPPING
	AGS_IslandState* State = WorldContext && WorldContext->GetWorld() ? WorldContext->GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	if (State && State->HasAuthority())
	{
		State->OrderRocketPart(PartId);
		if (bTonight)
		{
			State->RocketPartsOrdered.Last().DueDay = State->CurrentDay;
			for (TActorIterator<ARocketSiteBase> It(State->GetWorld()); It; ++It)
			{
				It->ServerSendOrders();
			}
		}
	}
#endif
}

void URYTestLibrary::LayFishForTest(ACH_Prisoner* Prisoner, FName Kind, float Kg)
{
#if !UE_BUILD_SHIPPING
	// Later: called from Python itself the messages to his machine would stay on this one
	RunLater(Prisoner ? Prisoner->GetWorld() : nullptr, 0.f, [Who = TWeakObjectPtr<ACH_Prisoner>(Prisoner), Kind, Kg]()
	{
		for (int32 i = 0; Who.IsValid() && i < static_cast<int32>(ESeaCatchType::Count); ++i)
		{
			if (FRYSeaCatch::RowName(static_cast<ESeaCatchType>(i)) == Kind)
			{
				AFishSurgery::BeginWithFish(Who.Get(), FRYSeaCatch::FishItem(static_cast<ESeaCatchType>(i), Kg));
			}
		}
	});
#endif
}

FTransform URYTestLibrary::GymOwnViewForTest(ACH_Prisoner* Prisoner, USkeletalMesh* Arms, float Pitch, int32 Kind, float Charge, float Curl, int32 PunchFist, FVector PunchAt, float PunchSeconds)
{
#if WITH_EDITOR
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	URYFirstPersonHands* Hands = Prisoner ? Prisoner->GetFirstPersonHands() : nullptr;
	UCameraComponent* Camera = Prisoner ? Prisoner->FindComponentByClass<UCameraComponent>() : nullptr;
	if (!World || World->IsGameWorld() || !Hands || !Camera || !Arms)
	{
		return FTransform::Identity;
	}
	if (!Prisoner->Controller)
	{
		Prisoner->Controller = World->SpawnActor<AAIController>(); // not possessed: only the view is needed
		Prisoner->Controller->SetFlags(RF_Transient);
	}
	const FRotator Eyes(Pitch, Prisoner->GetActorRotation().Yaw, 0.f);
	Prisoner->Controller->SetControlRotation(Eyes);
	Camera->SetWorldRotation(Eyes);
	GFrameCounter = FMath::Max<uint64>(GFrameCounter, 1); // a commandlet stands at 0, which the hands read as "never held"
	Prisoner->GetMesh()->SetVisibility(false, true);
	Hands->SetHandMesh(Arms);
	Hands->SetOnlyOwnerSee(false);
	AGymWeight* Weight = Kind >= 0 ? AGymWeight::SpawnOne(World, Kind, Prisoner->GetActorTransform()) : nullptr;
	if (Weight)
	{
		Weight->DispatchBeginPlay();
		Prisoner->GetCarryComponent()->AttachCheckedActor(Weight);
	}
	constexpr float Step = 1.f / 60.f;
	for (float T = -1.f; T < FMath::Max(0.f, PunchSeconds); T += Step)
	{
		if (Weight)
		{
			Weight->ShowInOwnView(*Prisoner, Charge, Curl);
		}
		if (PunchFist >= 0 && T < 0.f && T + Step >= 0.f)
		{
			Hands->PlayGesture(ERYHandGesture::Punch, PunchAt, PunchFist);
		}
		Hands->UpdateHands(Step, true, nullptr);
	}
	return FTransform(Eyes, Camera->GetComponentLocation());
#else
	return FTransform::Identity;
#endif
}

TArray<FVector> URYTestLibrary::PoseCarrierForTest(ACH_Prisoner* Prisoner, USkeletalMesh* Look, FName What, UStaticMesh* Mesh, FTransform MeshAt, float Seconds, float Speed, float Pitch)
{
	TArray<FVector> Palms;
#if !UE_BUILD_SHIPPING
	USkeletalMeshComponent* Body = Prisoner ? Prisoner->GetMesh() : nullptr;
	if (!Body || !Look)
	{
		return Palms;
	}
	UWorld* World = Prisoner->GetWorld();
	Body->SetSkeletalMesh(Look);
	for (int32 i = 0; i < Body->GetNumMaterials(); ++i)
	{
		Body->SetMaterial(i, Look->GetMaterials()[i].MaterialInterface);
	}
	Body->SetAnimInstanceClass(UABP_Prisoner::StaticClass());
	Body->InitAnim(true);
	UCOMP_PrisonerCarry* Carry = Prisoner->GetCarryComponent();
	Prisoner->GetToolsComponent()->Server_EquipToolSlot(0); // as every pick-up does
	AActor* Thing = nullptr;
	const bool bOwnPlace = What == TEXT("Mesh"), bBox = What == TEXT("Box"), bFish = What == TEXT("Fish"), bTool = What == TEXT("Pick") || What == TEXT("Axe") || What == TEXT("Rod");
	if (bOwnPlace || bBox)
	{
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(Prisoner->GetActorLocation(), Prisoner->GetActorRotation());
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		A->SetActorRelativeScale3D(MeshAt.GetScale3D());
		Thing = A;
		if (bOwnPlace)
		{
			A->AttachToComponent(Prisoner->GetRootComponent(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
			A->SetActorRelativeLocation(MeshAt.GetLocation());
			A->SetActorRelativeRotation(MeshAt.Rotator());
		}
	}
	else if (What == TEXT("None"))
	{
		Thing = nullptr;
	}
	else if (bTool) // G-82: of the levels he has
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(What == TEXT("Pick") ? 1 : What == TEXT("Axe") ? 2 : 3);
	}
	else if (bFish)
	{
		ACaughtSeaActor* Fish = World->SpawnActor<ACaughtSeaActor>(Prisoner->GetActorLocation(), FRotator::ZeroRotator);
		Fish->CatchState = ECaughtSeaState::HeldInHand;
		Fish->HoldingPrisoner = Prisoner;
		Prisoner->PickupFloppingFish(Fish);
		Thing = Fish;
	}
	else
	{
		const FVector At = Prisoner->GetActorLocation();
		if (What == TEXT("Ball"))
		{
			ASportsBall* Ball = World->SpawnActorDeferred<ASportsBall>(ASportsBall::StaticClass(), FTransform(At), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			Ball->BallMesh = Mesh;
			Ball->FinishSpawning(FTransform(At));
			Thing = Ball;
		}
		else if (FString Weight = What.ToString(); Weight.RemoveFromStart(TEXT("Weight"))) // G-124: Weight0 .. Weight10, a line of the table in GymWeight.cpp
		{
			Thing = AGymWeight::SpawnOne(World, FCString::Atoi(*Weight), FTransform(At));
		}
		else if (What == TEXT("LootStone") || What == TEXT("LootFind"))
		{
			Thing = ACaveOddity::PopLoot(World, What == TEXT("LootStone") ? 4 : 0, 0, At, FVector::ZeroVector, At);
		}
		else if (FString Corn = What.ToString(); Corn.RemoveFromStart(TEXT("Basket"))) // G-78: Basket13 = with 13 cobs, Basket13L5 = of the fifth level
		{
			FString Level = TEXT("1");
			Corn.Split(TEXT("L"), &Corn, &Level);
			Thing = ACaveOddity::PopBasket(World, FCString::Atoi(*Corn), At, FCString::Atoi(*Level));
		}
		else
		{
			Thing = ACaveOddity::Pop(World, What, At, FVector::ZeroVector);
		}
	}
	if (Thing)
	{
		Thing->DispatchBeginPlay(); // an editor world does not; most of them put on their mesh there
	}
	else if (What != TEXT("None") && !bTool)
	{
		return Palms;
	}
	if (Thing && !bFish && !bOwnPlace)
	{
		Carry->AttachCheckedActor(Thing);
	}
	Prisoner->GetCharacterMovement()->Velocity = Prisoner->GetActorForwardVector() * Speed;
	Prisoner->SetRemoteViewPitch(Pitch);
	constexpr float Step = 1.f / 30.f;
	double Cost = 0.0;
	int32 Frames = 0;
	for (float T = 0.f; T < Seconds; T += Step)
	{
		const double Before = FPlatformTime::Seconds();
		if (!Thing)
		{
		}
		else if (bOwnPlace)
		{
			Carry->HoldMeshInBodyHands(Cast<AStaticMeshActor>(Thing)->GetStaticMeshComponent());
		}
		else if (bBox)
		{
			Carry->TickComponent(Step, LEVELTICK_All, nullptr);
		}
		else
		{
			Thing->Tick(Step);
		}
		Body->TickAnimation(Step, false);
		Body->RefreshBoneTransforms();
		Cost += FPlatformTime::Seconds() - Before;
		++Frames;
	}
	UE_LOG(LogTemp, Warning, TEXT("VV %s: %.4f ms a frame for the body and what it carries"), *What.ToString(), 1000.0 * Cost / FMath::Max(1, Frames));
	if (!Thing)
	{
		return Palms;
	}
	const FTransform Facing(FRotator(0.f, Prisoner->GetActorRotation().Yaw, 0.f), Thing->GetComponentsBoundingBox(true).GetCenter());
	for (const TCHAR* Hand : { TEXT("LeftHandMiddle1"), TEXT("RightHandMiddle1") })
	{
		Palms.Add(Facing.InverseTransformPosition(Body->GetBoneLocation(FName(Hand))));
	}
#endif
	return Palms;
}
