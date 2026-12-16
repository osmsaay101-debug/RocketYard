#include "Environment/RYLightBudgetSubsystem.h"

#include "Components/LocalLightComponent.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "UObject/UObjectIterator.h"

bool URYLightBudgetSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	// a dedicated server draws nothing
	return Super::ShouldCreateSubsystem(Outer) && !IsRunningDedicatedServer();
}

bool URYLightBudgetSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

float URYLightBudgetSubsystem::DrawDistanceForRadius(float AttenuationRadius) const
{
	return FMath::Clamp(AttenuationRadius * RadiusToDrawDistance, MinDrawDistance, MaxDrawDistance);
}

int32 URYLightBudgetSubsystem::ApplyBudget()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return 0;
	}
	int32 Changed = 0;
	for (TObjectIterator<ULocalLightComponent> It(RF_ClassDefaultObject, true, EInternalObjectFlags::Garbage); It; ++It)
	{
		ULocalLightComponent* Light = *It;
		if (!Light || Light->GetWorld() != World || Light->MaxDrawDistance > 0.f)
		{
			continue; // another world, or a light that already has its own distance
		}
		Light->MaxDrawDistance = DrawDistanceForRadius(Light->AttenuationRadius);
		Light->MaxDistanceFadeRange = FMath::Min(FadeRange, Light->MaxDrawDistance * 0.5f);
		Light->MarkRenderStateDirty();
		++Changed;
	}
	return Changed;
}

void URYLightBudgetSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	ApplyBudget();
	if (RescanSeconds > 0.f)
	{
		InWorld.GetTimerManager().SetTimer(RescanTimer, FTimerDelegate::CreateWeakLambda(this, [this]() { ApplyBudget(); }),
			RescanSeconds, true);
	}
}

void URYLightBudgetSubsystem::Deinitialize()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(RescanTimer);
	}
	Super::Deinitialize();
}
