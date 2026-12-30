#include "AI_And_Events/XRayFuseBox.h"

AXRayFuseBox::AXRayFuseBox()
{
	bNetLoadOnClient = false;
	SetActorEnableCollision(false);
	SetHidden(true);
}

void AXRayFuseBox::BeginPlay()
{
	Super::BeginPlay();
	Destroy();
}
